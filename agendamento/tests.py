"""
Cenários obrigatórios de teste (seção 5 do enunciado).
Executar com:  python manage.py test agendamento -v 2
"""
import copy
import io
import shutil
import sys
import tempfile
from datetime import timedelta
from decimal import Decimal

import django
from django.core.files.uploadedfile import SimpleUploadedFile
from django.template.context import BaseContext
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .models import Agendamento, Barbeiro, Cliente, Galeria, Servico, Usuario

SENHA = 'SenhaForte#2026'

# Compatibilidade: Django < 5.2 + Python 3.14 quebra o copy() de Context usado pelo cliente de testes.
# Mesma correção aplicada no Django 5.2.8 (apenas para a execução dos testes).
if sys.version_info >= (3, 14) and django.VERSION < (5, 2):
    def _copy_context(self):
        duplicate = BaseContext()
        duplicate.__class__ = self.__class__
        duplicate.__dict__ = copy.copy(self.__dict__)
        duplicate.dicts = self.dicts[:]
        return duplicate
    BaseContext.__copy__ = _copy_context


def criar_cliente(username, cpf, telefone):
    usuario = Usuario.objects.create_user(username, f'{username}@ex.com', SENHA, tipo_usuario='CLIENTE')
    return Cliente.objects.create(usuario=usuario, cpf=cpf, nome=username.title(), telefone=telefone,
                                  email=f'{username}@ex.com', faixa_etaria='ADULTO', sexo='MASCULINO')


def criar_barbeiro(username, telefone):
    usuario = Usuario.objects.create_user(username, f'{username}@ex.com', SENHA, tipo_usuario='BARBEIRO')
    return Barbeiro.objects.create(usuario=usuario, nome=username.title(), telefone=telefone, especialidade='CABELO')


class BaseTeste(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cliente = criar_cliente('joao', '11111111111', '49999990001')
        cls.outro_cliente = criar_cliente('maria', '22222222222', '49999990002')
        cls.barbeiro = criar_barbeiro('carlos', '49999990003')
        cls.outro_barbeiro = criar_barbeiro('pedro', '49999990004')
        cls.corte = Servico.objects.create(tipo='CABELO', duracao=45, preco=Decimal('35.00'))
        cls.barba = Servico.objects.create(tipo='BARBA', duracao=30, preco=Decimal('25.00'))
        cls.inativo = Servico.objects.create(tipo='DEPILACAO_NASAL', duracao=10, preco=Decimal('10.00'), ativo=False)
        cls.amanha = timezone.localdate() + timedelta(days=1)

    def entrar(self, perfil):
        self.client.force_login(perfil.usuario)

    def agendar(self, servico, barbeiro, horario, data=None):
        return self.client.post(reverse('novo_agendamento'), {
            'servico': servico.pk, 'barbeiro': barbeiro.pk,
            'data_agendamento': (data or self.amanha).isoformat(), 'horario': horario, 'observacao': '',
        })

    def criar_agendamento(self, cliente, barbeiro, horario='14:00', servico=None, **extra):
        servico = servico or self.corte
        return Agendamento.objects.create(cliente=cliente, barbeiro=barbeiro, servico=servico,
                                          data_agendamento=self.amanha, horario=horario,
                                          valor_total=servico.preco, **extra)


class AutenticacaoTests(BaseTeste):
    def test_cadastro_username_existente_rejeitado(self):
        resposta = self.client.post(reverse('cadastro_usuario'), {
            'username': 'joao', 'email': 'novo@ex.com', 'tipo_usuario': 'CLIENTE',
            'password1': SENHA, 'password2': SENHA})
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(Usuario.objects.filter(username='joao').count(), 1)
        self.assertContains(resposta, 'já existe')
        self.assertIn('username', resposta.context['form'].errors)
        self.assertRegex(resposta.content.decode(), r'name="username"[^>]*class="[^"]*is-invalid')

    def test_cadastro_email_existente_rejeitado(self):
        resposta = self.client.post(reverse('cadastro_usuario'), {
            'username': 'novo_usuario', 'email': 'JOAO@EX.COM', 'tipo_usuario': 'CLIENTE',
            'password1': SENHA, 'password2': SENHA})
        self.assertEqual(resposta.status_code, 200)
        self.assertFalse(Usuario.objects.filter(username='novo_usuario').exists())
        self.assertIn('email', resposta.context['form'].errors)
        self.assertContains(resposta, 'Já existe um usuário cadastrado com este e-mail.')
        self.assertRegex(resposta.content.decode(), r'name="email"[^>]*class="[^"]*is-invalid')

    def test_cadastro_email_barbeiro_existente_rejeitado(self):
        resposta = self.client.post(reverse('cadastro_usuario'), {
            'username': 'outro_novo', 'email': 'carlos@ex.com', 'tipo_usuario': 'BARBEIRO',
            'password1': SENHA, 'password2': SENHA})
        self.assertEqual(resposta.status_code, 200)
        self.assertFalse(Usuario.objects.filter(username='outro_novo').exists())
        self.assertIn('email', resposta.context['form'].errors)
        self.assertRegex(resposta.content.decode(), r'name="email"[^>]*class="[^"]*is-invalid')

    def test_cadastro_senha_fraca_destaca_campo_senha(self):
        resposta = self.client.post(reverse('cadastro_usuario'), {
            'username': 'novo_fraco', 'email': 'fraco@ex.com', 'tipo_usuario': 'CLIENTE',
            'password1': '123', 'password2': '123'})
        self.assertEqual(resposta.status_code, 200)
        self.assertIn('password1', resposta.context['form'].errors)
        self.assertRegex(resposta.content.decode(), r'name="password1"[^>]*class="[^"]*is-invalid')

    def test_cadastro_senha_confirmacao_diferente(self):
        resposta = self.client.post(reverse('cadastro_usuario'), {
            'username': 'novo', 'email': 'novo@ex.com', 'tipo_usuario': 'CLIENTE',
            'password1': SENHA, 'password2': 'outra'})
        self.assertFalse(Usuario.objects.filter(username='novo').exists())
        self.assertIn('password2', resposta.context['form'].errors)
        self.assertRegex(resposta.content.decode(), r'name="password2"[^>]*class="[^"]*is-invalid')

    def test_cadastro_valido_guarda_senha_com_hash_e_redireciona_para_perfil(self):
        resposta = self.client.post(reverse('cadastro_usuario'), {
            'username': 'novo', 'email': 'novo@ex.com', 'tipo_usuario': 'BARBEIRO',
            'password1': SENHA, 'password2': SENHA})
        self.assertRedirects(resposta, reverse('cadastrar_perfil'))
        usuario = Usuario.objects.get(username='novo')
        self.assertNotEqual(usuario.password, SENHA)
        self.assertTrue(usuario.check_password(SENHA))

    def test_login_credenciais_incorretas(self):
        resposta = self.client.post(reverse('login'), {'username': 'joao', 'password': 'errada'})
        self.assertContains(resposta, 'Usuário ou senha inválidos')
        self.assertNotIn('_auth_user_id', self.client.session)
        html = resposta.content.decode()
        self.assertRegex(html, r'name="username"[^>]*class="[^"]*is-invalid')
        self.assertRegex(html, r'name="password"[^>]*class="[^"]*is-invalid')

    def test_logout_somente_post(self):
        self.entrar(self.cliente)
        self.assertEqual(self.client.get(reverse('sair')).status_code, 405)
        self.client.post(reverse('sair'))
        self.assertNotIn('_auth_user_id', self.client.session)


class PerfilTests(BaseTeste):
    def test_cpf_duplicado_rejeitado(self):
        usuario = Usuario.objects.create_user('novo', 'n@ex.com', SENHA, tipo_usuario='CLIENTE')
        self.client.force_login(usuario)
        resposta = self.client.post(reverse('cadastrar_perfil'), {
            'cpf': '111.111.111-11', 'nome': 'Novo', 'telefone': '(49) 98888-7777', 'email': 'n@ex.com',
            'faixa_etaria': 'ADULTO', 'sexo': 'MASCULINO'})
        self.assertFalse(Cliente.objects.filter(usuario=usuario).exists())
        self.assertContains(resposta, 'Já existe um cliente cadastrado com este CPF.')
        self.assertRegex(resposta.content.decode(), r'name="cpf"[^>]*class="[^"]*is-invalid')

    def test_telefone_mascarado_cliente_valido_e_duplicado(self):
        usuario = Usuario.objects.create_user('novo_tel', 'ntel@ex.com', SENHA, tipo_usuario='CLIENTE')
        self.client.force_login(usuario)
        get_resp = self.client.get(reverse('cadastrar_perfil'))
        self.assertContains(get_resp, 'data-mask="cpf"')
        self.assertContains(get_resp, 'placeholder="000.000.000-00"')
        self.assertContains(get_resp, 'data-mask="telefone"')
        self.assertContains(get_resp, 'placeholder="(49) 99999-9999"')
        # Conflito com telefone já cadastrado destaca o campo em vermelho
        dup_resp = self.client.post(reverse('cadastrar_perfil'), {
            'cpf': '333.333.333-33', 'nome': 'Novo', 'telefone': '(49) 99999-0001', 'email': 'ntel@ex.com',
            'faixa_etaria': 'ADULTO', 'sexo': 'MASCULINO'})
        self.assertFalse(Cliente.objects.filter(usuario=usuario).exists())
        self.assertIn('telefone', dup_resp.context['form'].errors)
        self.assertRegex(dup_resp.content.decode(), r'name="telefone"[^>]*class="[^"]*is-invalid')
        # CPF e telefone válidos com máscara salvam somente dígitos
        ok_resp = self.client.post(reverse('cadastrar_perfil'), {
            'cpf': '333.333.333-33', 'nome': 'Novo', 'telefone': '(49) 98888-7777', 'email': 'ntel@ex.com',
            'faixa_etaria': 'ADULTO', 'sexo': 'MASCULINO'})
        self.assertRedirects(ok_resp, reverse('inicio'))
        cliente_salvo = Cliente.objects.get(usuario=usuario)
        self.assertEqual(cliente_salvo.cpf, '33333333333')
        self.assertEqual(cliente_salvo.telefone, '49988887777')

    def test_telefone_duplicado_barbeiro_rejeitado(self):
        usuario = Usuario.objects.create_user('novo', 'n@ex.com', SENHA, tipo_usuario='BARBEIRO')
        self.client.force_login(usuario)
        resposta = self.client.post(reverse('cadastrar_perfil'), {
            'nome': 'Novo', 'telefone': '(49) 99999-0003', 'especialidade': 'BARBA'})
        self.assertFalse(Barbeiro.objects.filter(usuario=usuario).exists())
        self.assertIn('telefone', resposta.context['form'].errors)
        self.assertRegex(resposta.content.decode(), r'name="telefone"[^>]*class="[^"]*is-invalid')

    def test_email_duplicado_cliente_destaca_campo(self):
        usuario = Usuario.objects.create_user('novo_mail', 'nmail@ex.com', SENHA, tipo_usuario='CLIENTE')
        self.client.force_login(usuario)
        resposta = self.client.post(reverse('cadastrar_perfil'), {
            'cpf': '44444444444', 'nome': 'Novo', 'telefone': '(49) 98888-6666', 'email': 'carlos@ex.com',
            'faixa_etaria': 'ADULTO', 'sexo': 'MASCULINO'})
        self.assertFalse(Cliente.objects.filter(usuario=usuario).exists())
        self.assertIn('email', resposta.context['form'].errors)
        self.assertRegex(resposta.content.decode(), r'name="email"[^>]*class="[^"]*is-invalid')

    def test_cliente_edita_somente_os_proprios_dados(self):
        self.entrar(self.cliente)
        get_resp = self.client.get(reverse('meu_perfil'))
        self.assertContains(get_resp, 'value="111.111.111-11"')
        self.assertContains(get_resp, 'value="(49) 99999-0001"')
        self.client.post(reverse('meu_perfil'), {
            'cpf': '22222222222', 'nome': 'João Atualizado', 'telefone': '(49) 99999-0001',
            'email': 'joao@ex.com', 'faixa_etaria': 'ADULTO', 'sexo': 'MASCULINO'})
        self.cliente.refresh_from_db()
        self.outro_cliente.refresh_from_db()
        self.assertEqual(self.cliente.nome, 'João Atualizado')
        self.assertEqual(self.cliente.cpf, '11111111111')  # CPF não pode ser trocado
        self.assertEqual(self.outro_cliente.nome, 'Maria')


class PermissaoTests(BaseTeste):
    def test_visitante_ve_servicos_ativos_e_galeria(self):
        resposta = self.client.get(reverse('servicos'))
        self.assertContains(resposta, 'Cabelo')
        self.assertNotContains(resposta, 'Depilação Nasal')
        self.assertEqual(self.client.get(reverse('galeria')).status_code, 200)

    def test_visitante_redirecionado_ao_login(self):
        resposta = self.client.get(reverse('novo_agendamento'))
        self.assertRedirects(resposta, f"{reverse('login')}?next={reverse('novo_agendamento')}")

    def test_cliente_tentando_acessar_cadastro_de_servicos(self):
        self.entrar(self.cliente)
        self.assertEqual(self.client.get(reverse('novo_servico')).status_code, 403)
        self.assertEqual(self.client.get(reverse('gerenciar_servicos')).status_code, 403)
        self.assertEqual(self.client.post(reverse('alternar_servico', args=[self.corte.pk])).status_code, 403)

    def test_cliente_nao_cadastra_foto(self):
        self.entrar(self.cliente)
        self.assertEqual(self.client.get(reverse('nova_foto')).status_code, 403)

    def test_barbeiro_nao_realiza_agendamento(self):
        self.entrar(self.barbeiro)
        self.assertEqual(self.client.get(reverse('novo_agendamento')).status_code, 403)

    def test_barbeiro_acessando_agendamento_de_outro_barbeiro(self):
        ag = self.criar_agendamento(self.cliente, self.outro_barbeiro)
        self.entrar(self.barbeiro)
        self.assertEqual(self.client.post(reverse('cancelar_agendamento', args=[ag.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse('concluir_agendamento', args=[ag.pk])).status_code, 403)
        # o agendamento de outro barbeiro também não aparece na agenda (nem no modal)
        resposta = self.client.get(reverse('meus_agendamentos'))
        self.assertNotContains(resposta, f'id="agendamento-{ag.pk}"')

    def test_registro_inexistente(self):
        self.entrar(self.cliente)
        self.assertEqual(self.client.post(reverse('cancelar_agendamento', args=[9999])).status_code, 404)


class ServicoTests(BaseTeste):
    def test_preco_e_duracao_maiores_que_zero(self):
        self.entrar(self.barbeiro)
        resposta = self.client.post(reverse('novo_servico'), {'tipo': 'BARBA', 'duracao': 0, 'preco': '0', 'ativo': 'on'})
        self.assertEqual(Servico.objects.count(), 3)
        html = resposta.content.decode()
        self.assertRegex(html, r'name="duracao"[^>]*class="[^"]*is-invalid')
        self.assertRegex(html, r'name="preco"[^>]*class="[^"]*is-invalid')

    def test_barbeiro_ativa_e_desativa(self):
        self.entrar(self.barbeiro)
        self.client.post(reverse('alternar_servico', args=[self.corte.pk]))
        self.corte.refresh_from_db()
        self.assertFalse(self.corte.ativo)


class AgendamentoTests(BaseTeste):
    def test_agendamento_valido_calcula_valor_e_identifica_cliente(self):
        self.entrar(self.cliente)
        resposta = self.agendar(self.corte, self.barbeiro, '10:00')
        self.assertRedirects(resposta, reverse('meus_agendamentos'))
        ag = Agendamento.objects.get()
        self.assertEqual(ag.cliente, self.cliente)
        self.assertEqual(ag.valor_total, self.corte.preco)
        self.assertEqual(ag.status, Agendamento.AGENDADO)

    def test_mesmo_barbeiro_mesmo_horario_rejeitado(self):
        self.criar_agendamento(self.outro_cliente, self.barbeiro, '14:00')
        self.entrar(self.cliente)
        resposta = self.agendar(self.corte, self.barbeiro, '14:00')
        self.assertContains(resposta, 'já possui um atendimento')
        self.assertIn('horario', resposta.context['form'].errors)
        self.assertRegex(resposta.content.decode(), r'name="horario"[^>]*class="[^"]*is-invalid')
        self.assertEqual(Agendamento.objects.count(), 1)

    def test_sobreposicao_pela_duracao_rejeitada(self):
        # Atendimento das 14h às 14h45 -> 14h30 deve ser rejeitado
        self.criar_agendamento(self.outro_cliente, self.barbeiro, '14:00')
        self.entrar(self.cliente)
        resposta = self.agendar(self.barba, self.barbeiro, '14:30')
        self.assertContains(resposta, 'das 14:00 às 14:45')
        self.assertIn('horario', resposta.context['form'].errors)
        self.assertRegex(resposta.content.decode(), r'name="horario"[^>]*class="[^"]*is-invalid')
        self.assertEqual(Agendamento.objects.count(), 1)

    def test_horario_logo_apos_termino_aceito(self):
        self.criar_agendamento(self.outro_cliente, self.barbeiro, '14:00')
        self.entrar(self.cliente)
        self.agendar(self.barba, self.barbeiro, '14:45')
        self.assertEqual(Agendamento.objects.count(), 2)

    def test_cliente_dois_barbeiros_mesmo_horario_rejeitado(self):
        self.criar_agendamento(self.cliente, self.barbeiro, '14:00')
        self.entrar(self.cliente)
        resposta = self.agendar(self.corte, self.outro_barbeiro, '14:00')
        self.assertContains(resposta, 'Você já possui um agendamento')
        self.assertIn('horario', resposta.context['form'].errors)
        self.assertRegex(resposta.content.decode(), r'name="horario"[^>]*class="[^"]*is-invalid')
        self.assertEqual(Agendamento.objects.count(), 1)

    def test_agendamento_cancelado_libera_horario(self):
        self.criar_agendamento(self.outro_cliente, self.barbeiro, '14:00', status=Agendamento.CANCELADO)
        self.entrar(self.cliente)
        self.agendar(self.corte, self.barbeiro, '14:00')
        self.assertEqual(Agendamento.objects.filter(status=Agendamento.AGENDADO).count(), 1)

    def test_data_passada_rejeitada(self):
        self.entrar(self.cliente)
        ontem = timezone.localdate() - timedelta(days=1)
        resposta = self.agendar(self.corte, self.barbeiro, '10:00', data=ontem)
        self.assertContains(resposta, 'anterior ao momento atual')
        self.assertIn('data_agendamento', resposta.context['form'].errors)
        self.assertRegex(resposta.content.decode(), r'name="data_agendamento"[^>]*class="[^"]*is-invalid')
        self.assertFalse(Agendamento.objects.exists())

    def test_servico_inativo_indisponivel(self):
        self.entrar(self.cliente)
        resposta = self.agendar(self.inativo, self.barbeiro, '10:00')
        self.assertContains(resposta, 'Serviço indisponível para agendamento')
        self.assertIn('servico', resposta.context['form'].errors)
        self.assertRegex(resposta.content.decode(), r'name="servico"[^>]*class="[^"]*is-invalid')
        self.assertFalse(Agendamento.objects.exists())


class ConsultaECancelamentoTests(BaseTeste):
    def test_cliente_consulta_somente_seus_agendamentos(self):
        self.criar_agendamento(self.cliente, self.barbeiro, '10:00')
        self.criar_agendamento(self.outro_cliente, self.barbeiro, '15:00')
        self.entrar(self.cliente)
        resposta = self.client.get(reverse('meus_agendamentos'))
        self.assertEqual([a.cliente for a in resposta.context['agendamentos']], [self.cliente])

    def test_barbeiro_consulta_somente_os_seus(self):
        self.criar_agendamento(self.cliente, self.barbeiro, '10:00')
        self.criar_agendamento(self.outro_cliente, self.outro_barbeiro, '10:00')
        self.entrar(self.barbeiro)
        agendamentos = self.client.get(reverse('meus_agendamentos')).context['agendamentos']
        self.assertEqual([a.barbeiro for a in agendamentos], [self.barbeiro])

    def test_tabela_unica_com_status_e_modal_de_detalhes(self):
        futuro = self.criar_agendamento(self.cliente, self.barbeiro, '10:00')
        anterior = self.criar_agendamento(self.cliente, self.barbeiro, '09:00', status=Agendamento.CONCLUIDO)
        Agendamento.objects.filter(pk=anterior.pk).update(
            data_agendamento=timezone.localdate() - timedelta(days=3))
        self.entrar(self.cliente)
        resposta = self.client.get(reverse('meus_agendamentos'))
        self.assertEqual(len(resposta.context['agendamentos']), 2)
        self.assertContains(resposta, 'Agendado')
        self.assertContains(resposta, 'Concluído')
        self.assertContains(resposta, f'data-bs-target="#agendamento-{futuro.pk}"')
        self.assertContains(resposta, f'id="agendamento-{anterior.pk}"')
        self.assertNotContains(resposta, 'Anteriores')

    def test_cliente_cancelando_agendamento_de_outro_cliente(self):
        ag = self.criar_agendamento(self.outro_cliente, self.barbeiro)
        self.entrar(self.cliente)
        self.assertEqual(self.client.post(reverse('cancelar_agendamento', args=[ag.pk])).status_code, 403)
        ag.refresh_from_db()
        self.assertEqual(ag.status, Agendamento.AGENDADO)

    def test_cancelamento_pede_confirmacao_e_usa_post(self):
        ag = self.criar_agendamento(self.cliente, self.barbeiro)
        self.entrar(self.cliente)
        self.assertContains(self.client.get(reverse('meus_agendamentos')), 'Deseja realmente cancelar')
        self.assertEqual(self.client.get(reverse('cancelar_agendamento', args=[ag.pk])).status_code, 405)
        ag.refresh_from_db()
        self.assertEqual(ag.status, Agendamento.AGENDADO)
        self.client.post(reverse('cancelar_agendamento', args=[ag.pk]))
        ag.refresh_from_db()
        self.assertEqual(ag.status, Agendamento.CANCELADO)

    def test_nao_cancela_agendamento_concluido(self):
        ag = self.criar_agendamento(self.cliente, self.barbeiro, status=Agendamento.CONCLUIDO)
        self.entrar(self.cliente)
        self.client.post(reverse('cancelar_agendamento', args=[ag.pk]))
        ag.refresh_from_db()
        self.assertEqual(ag.status, Agendamento.CONCLUIDO)

    def test_barbeiro_exclui_somente_cancelados(self):
        ag = self.criar_agendamento(self.cliente, self.barbeiro)
        self.entrar(self.barbeiro)
        self.client.post(reverse('excluir_agendamento', args=[ag.pk]))
        self.assertTrue(Agendamento.objects.filter(pk=ag.pk).exists())
        ag.status = Agendamento.CANCELADO
        ag.save()
        self.client.post(reverse('excluir_agendamento', args=[ag.pk]))
        self.assertFalse(Agendamento.objects.filter(pk=ag.pk).exists())


def imagem_teste():
    buffer = io.BytesIO()
    Image.new('RGB', (400, 400), 'gray').save(buffer, 'PNG')
    return SimpleUploadedFile('teste.png', buffer.getvalue(), content_type='image/png')


class GaleriaTests(BaseTeste):
    def setUp(self):
        self.media = tempfile.mkdtemp()
        self.override = override_settings(MEDIA_ROOT=self.media)
        self.override.enable()

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.media, ignore_errors=True)

    def test_barbeiro_cadastrando_foto_vinculada_ao_proprio_perfil(self):
        self.entrar(self.barbeiro)
        self.client.post(reverse('nova_foto'), {'foto': imagem_teste(), 'descricao': 'Degradê'})
        foto = Galeria.objects.get()
        self.assertEqual(foto.barbeiro, self.barbeiro)
        self.assertEqual(foto.data, timezone.localdate())

    def test_galeria_publica_tem_modal(self):
        Galeria.objects.create(barbeiro=self.barbeiro, foto=imagem_teste(), descricao='Degradê')
        resposta = self.client.get(reverse('galeria'))
        self.assertContains(resposta, 'id="fotoModal"')
        self.assertContains(resposta, 'modal-fullscreen')
        self.assertContains(resposta, 'data-bs-toggle="modal"')
        self.assertContains(resposta, 'data-barbeiro="Carlos"')

    def test_minhas_fotos_tem_modal_tela_cheia(self):
        Galeria.objects.create(barbeiro=self.barbeiro, foto=imagem_teste(), descricao='Degradê')
        self.entrar(self.barbeiro)
        resposta = self.client.get(reverse('minhas_fotos'))
        self.assertContains(resposta, 'id="fotoModal"')
        self.assertContains(resposta, 'modal-fullscreen')
        self.assertContains(resposta, 'data-bs-toggle="modal"')

    def test_barbeiro_nao_gerencia_foto_de_outro(self):
        foto = Galeria.objects.create(barbeiro=self.outro_barbeiro, foto=imagem_teste(), descricao='X')
        self.entrar(self.barbeiro)
        self.assertEqual(self.client.post(reverse('excluir_foto', args=[foto.pk])).status_code, 403)
        self.assertTrue(Galeria.objects.filter(pk=foto.pk).exists())
