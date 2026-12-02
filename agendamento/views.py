from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .decorators import perfil_required
from .forms import (AgendamentoForm, BarbeiroForm, CadastroUsuarioForm, ClienteForm,
                    GaleriaForm, ServicoForm)
from .models import Agendamento, Galeria, Servico, Usuario

CLIENTE, BARBEIRO = Usuario.CLIENTE, Usuario.BARBEIRO


def _render_form(request, form, titulo, botao='Salvar', voltar=None, **extra):
    """Template único para todos os formulários (evita duplicação de HTML)."""
    contexto = {'form': form, 'titulo': titulo, 'botao': botao, 'voltar': voltar, **extra}
    return render(request, 'form.html', contexto)


def _confirmar(request, titulo, mensagem, botao, voltar, perigo=True):
    contexto = {'titulo': titulo, 'mensagem': mensagem, 'botao': botao, 'voltar': voltar, 'perigo': perigo}
    return render(request, 'confirmar.html', contexto)



def inicio(request):
    contexto = {}
    user = request.user
    if user.is_authenticated and user.perfil:
        contexto['proximos'] = _agendamentos_do_usuario(user).filter(
            _filtro_futuros(), status=Agendamento.AGENDADO)[:5]
    return render(request, 'index.html', contexto)


def servicos(request):
    return render(request, 'servicos.html', {'servicos': Servico.objects.filter(ativo=True)})


def galeria(request):
    fotos = Galeria.objects.select_related('barbeiro')
    return render(request, 'galeria.html', {'fotos': fotos})



def cadastro_usuario(request):
    if request.user.is_authenticated:
        return redirect('inicio')
    form = CadastroUsuarioForm(request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            usuario = form.save()
            login(request, usuario)
            messages.success(request, 'Conta criada! Agora complete seu cadastro.')
            return redirect('cadastrar_perfil')
        messages.error(request, 'Não foi possível criar a conta. Corrija os campos indicados.')
    return _render_form(request, form, 'Criar conta', 'Criar conta')


@require_POST
def sair(request):
    logout(request)
    messages.info(request, 'Você saiu do sistema.')
    return redirect('inicio')


def _form_perfil(usuario):
    if usuario.is_cliente:
        return ClienteForm
    if usuario.is_barbeiro:
        return BarbeiroForm
    raise PermissionDenied('Este usuário não possui perfil de cliente ou barbeiro.')


@login_required
def cadastrar_perfil(request):
    usuario = request.user
    if usuario.perfil:
        messages.info(request, 'Seu cadastro já foi realizado.')
        return redirect('meu_perfil')
    FormPerfil = _form_perfil(usuario)
    form = FormPerfil(request.POST or None, initial={'email': usuario.email}, usuario=usuario)
    if request.method == 'POST':
        if form.is_valid():
            perfil = form.save(commit=False)
            perfil.usuario = usuario
            perfil.save()
            if usuario.is_cliente and perfil.email != usuario.email:
                usuario.email = perfil.email
                usuario.save(update_fields=['email'])
            messages.success(request, 'Cadastro concluído com sucesso.')
            return redirect('inicio')
        messages.error(request, 'Não foi possível salvar. Corrija os campos indicados.')
    titulo = f'Cadastro de {usuario.get_tipo_usuario_display().lower()}'
    return _render_form(request, form, titulo, 'Cadastrar')


@login_required
def meu_perfil(request):
    usuario = request.user
    perfil = usuario.perfil
    if perfil is None:
        return redirect('cadastrar_perfil')
    # O perfil é sempre obtido a partir do usuário autenticado: não há como editar o de outra pessoa.
    form = _form_perfil(usuario)(request.POST or None, instance=perfil, usuario=usuario)
    if request.method == 'POST':
        if form.is_valid():
            perfil = form.save()
            if usuario.is_cliente and perfil.email != usuario.email:
                usuario.email = perfil.email
                usuario.save(update_fields=['email'])
            messages.success(request, 'Dados atualizados com sucesso.')
            return redirect('meu_perfil')
        messages.error(request, 'Não foi possível salvar. Corrija os campos indicados.')
    return _render_form(request, form, 'Meus dados', 'Salvar alterações')



@perfil_required(BARBEIRO)
def gerenciar_servicos(request):
    lista = Servico.objects.order_by('-ativo', 'tipo')
    return render(request, 'servicos_gerenciar.html', {'servicos': lista})


@perfil_required(BARBEIRO)
def servico_form(request, pk=None):
    servico = get_object_or_404(Servico, pk=pk) if pk else None
    form = ServicoForm(request.POST or None, instance=servico)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            messages.success(request, 'Serviço salvo com sucesso.')
            return redirect('gerenciar_servicos')
        messages.error(request, 'Não foi possível salvar o serviço. Corrija os campos indicados.')
    titulo = 'Editar serviço' if servico else 'Novo serviço'
    return _render_form(request, form, titulo, voltar='gerenciar_servicos')


@perfil_required(BARBEIRO)
@require_POST
def alternar_servico(request, pk):
    servico = get_object_or_404(Servico, pk=pk)
    servico.ativo = not servico.ativo
    servico.save(update_fields=['ativo'])
    estado = 'ativado' if servico.ativo else 'desativado'
    messages.success(request, f'Serviço "{servico.get_tipo_display()}" {estado}.')
    return redirect('gerenciar_servicos')



def _agendamentos_do_usuario(usuario):
    """Nunca usa objects.all(): filtra sempre pelo dono do agendamento."""
    base = Agendamento.objects.select_related('cliente', 'barbeiro', 'servico')
    if usuario.is_cliente:
        return base.filter(cliente__usuario=usuario)
    if usuario.is_barbeiro:
        return base.filter(barbeiro__usuario=usuario)
    return base.none()


def _filtro_futuros():
    agora = timezone.localtime()
    return Q(data_agendamento__gt=agora.date()) | Q(data_agendamento=agora.date(), horario__gte=agora.time())


def _agendamento_autorizado(request, pk):
    agendamento = get_object_or_404(
        Agendamento.objects.select_related('cliente', 'barbeiro', 'servico'), pk=pk)
    usuario = request.user
    dono = ((usuario.is_cliente and agendamento.cliente.usuario_id == usuario.id) or
            (usuario.is_barbeiro and agendamento.barbeiro.usuario_id == usuario.id))
    if not dono:
        raise PermissionDenied('Você não tem permissão para acessar este agendamento.')
    return agendamento


@perfil_required(CLIENTE)
def novo_agendamento(request):
    form = AgendamentoForm(request.POST or None, cliente=request.user.cliente)
    if request.method == 'POST':
        if form.is_valid():
            agendamento = form.save()
            messages.success(
                request, f'Agendamento confirmado para {agendamento.data_agendamento:%d/%m/%Y} '
                         f'às {agendamento.horario:%H:%M}. Valor: R$ {agendamento.valor_total}.')
            return redirect('meus_agendamentos')
        messages.error(request, 'Não foi possível realizar o agendamento. Verifique as mensagens abaixo.')
    return _render_form(request, form, 'Novo agendamento', 'Agendar', voltar='meus_agendamentos',
                        servicos=Servico.objects.filter(ativo=True))


@perfil_required(CLIENTE, BARBEIRO)
def meus_agendamentos(request):
    agendamentos = _agendamentos_do_usuario(request.user).order_by('data_agendamento', 'horario')
    return render(request, 'agendamentos.html', {'agendamentos': agendamentos})



@perfil_required(CLIENTE, BARBEIRO)
@require_POST
def cancelar_agendamento(request, pk):
    agendamento = _agendamento_autorizado(request, pk)
    if not agendamento.pode_cancelar:
        messages.error(request, 'Este agendamento não pode ser cancelado: ele já foi realizado, '
                                'cancelado ou o horário já passou.')
    else:
        agendamento.status = Agendamento.CANCELADO
        agendamento.save(update_fields=['status'])
        messages.success(request, 'Agendamento cancelado com sucesso.')
    return redirect('meus_agendamentos')


@perfil_required(BARBEIRO)
@require_POST
def concluir_agendamento(request, pk):
    agendamento = _agendamento_autorizado(request, pk)
    if agendamento.status != Agendamento.AGENDADO:
        messages.error(request, 'Somente agendamentos em aberto podem ser concluídos.')
    else:
        agendamento.status = Agendamento.CONCLUIDO
        agendamento.save(update_fields=['status'])
        messages.success(request, 'Atendimento marcado como concluído.')
    return redirect('meus_agendamentos')


@perfil_required(BARBEIRO)
@require_POST
def excluir_agendamento(request, pk):
    agendamento = _agendamento_autorizado(request, pk)
    if agendamento.status != Agendamento.CANCELADO:
        messages.error(request, 'Para preservar o histórico, somente agendamentos cancelados podem ser excluídos.')
    else:
        agendamento.delete()
        messages.success(request, 'Agendamento excluído.')
    return redirect('meus_agendamentos')



def _foto_do_barbeiro(request, pk):
    foto = get_object_or_404(Galeria, pk=pk)
    if foto.barbeiro.usuario_id != request.user.id:
        raise PermissionDenied('Você só pode gerenciar as suas próprias fotografias.')
    return foto


@perfil_required(BARBEIRO)
def minhas_fotos(request):
    fotos = Galeria.objects.filter(barbeiro=request.user.barbeiro)
    return render(request, 'fotos_minhas.html', {'fotos': fotos})


@perfil_required(BARBEIRO)
def foto_form(request, pk=None):
    foto = _foto_do_barbeiro(request, pk) if pk else None
    form = GaleriaForm(request.POST or None, request.FILES or None, instance=foto)
    if request.method == 'POST':
        if form.is_valid():
            foto = form.save(commit=False)
            foto.barbeiro = request.user.barbeiro
            foto.save()
            messages.success(request, 'Fotografia salva na galeria.')
            return redirect('minhas_fotos')
        messages.error(request, 'Não foi possível salvar a fotografia. Corrija os campos indicados.')
    titulo = 'Editar fotografia' if pk else 'Nova fotografia'
    return _render_form(request, form, titulo, voltar='minhas_fotos', multipart=True)


@perfil_required(BARBEIRO)
def excluir_foto(request, pk):
    foto = _foto_do_barbeiro(request, pk)
    if request.method == 'POST':
        foto.foto.delete(save=False)
        foto.delete()
        messages.success(request, 'Fotografia excluída.')
        return redirect('minhas_fotos')
    return _confirmar(request, 'Excluir fotografia',
                      f'Deseja excluir a fotografia "{foto.descricao}"?', 'Sim, excluir', voltar='minhas_fotos')
