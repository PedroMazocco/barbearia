from datetime import datetime, timedelta

from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone
from stdimage.models import StdImageField


class Usuario(AbstractUser):
    CLIENTE = 'CLIENTE'
    BARBEIRO = 'BARBEIRO'
    TIPO_USUARIO_CHOICES = [
        (CLIENTE, 'Cliente'),
        (BARBEIRO, 'Barbeiro'),
    ]

    tipo_usuario = models.CharField('Tipo de Usuário', max_length=8, choices=TIPO_USUARIO_CHOICES)

    @property
    def is_cliente(self):
        return self.tipo_usuario == self.CLIENTE

    @property
    def is_barbeiro(self):
        return self.tipo_usuario == self.BARBEIRO

    @property
    def perfil(self):
        """Retorna o cadastro (Cliente ou Barbeiro) vinculado ao usuário, ou None."""
        if self.is_cliente and hasattr(self, 'cliente'):
            return self.cliente
        if self.is_barbeiro and hasattr(self, 'barbeiro'):
            return self.barbeiro
        return None

    def __str__(self):
        return self.username


class Cliente(models.Model):
    FAIXA_ETARIA_CHOICES = [
        ('CRIANCA', 'Criança'),
        ('ADOLESCENTE', 'Adolescente'),
        ('ADULTO', 'Adulto'),
        ('IDOSO', 'Idoso'),
    ]
    SEXO_CHOICES = [
        ('MASCULINO', 'Masculino'),
        ('FEMININO', 'Feminino'),
    ]
    usuario = models.OneToOneField(Usuario, on_delete=models.CASCADE, related_name='cliente')
    cpf = models.CharField('CPF', max_length=11, primary_key=True)
    nome = models.CharField('Nome', max_length=60)
    telefone = models.CharField('Telefone', max_length=13, unique=True)
    email = models.EmailField('E-mail', unique=True)
    faixa_etaria = models.CharField('Faixa Etária', max_length=15, choices=FAIXA_ETARIA_CHOICES)
    sexo = models.CharField('Sexo', max_length=10, choices=SEXO_CHOICES)

    def __str__(self):
        return self.nome


class Barbeiro(models.Model):
    ESPECIALIDADE_CHOICES = [
        ('CABELO', 'Cabelo'),
        ('BARBA', 'Barba'),
        ('DEPILACAO_NASAL', 'Depilação Nasal'),
        ('CABELO_SOBRANCELHA', 'Cabelo + Sobrancelha'),
    ]
    usuario = models.OneToOneField(Usuario, on_delete=models.CASCADE, related_name='barbeiro')
    nome = models.CharField('Nome', max_length=60)
    telefone = models.CharField('Telefone', max_length=13, unique=True)
    especialidade = models.CharField('Especialidade', max_length=20, choices=ESPECIALIDADE_CHOICES)

    class Meta:
        ordering = ['nome']

    def __str__(self):
        return f'{self.nome} ({self.get_especialidade_display()})'


class Servico(models.Model):
    SERVICO_CHOICES = Barbeiro.ESPECIALIDADE_CHOICES

    tipo = models.CharField('Serviço', max_length=20, choices=SERVICO_CHOICES)
    duracao = models.PositiveIntegerField(
        'Duração (min)', help_text='Duração em minutos',
        validators=[MinValueValidator(1, 'A duração deve ser maior que zero.')])
    preco = models.DecimalField(
        'Preço (R$)', max_digits=5, decimal_places=2,
        validators=[MinValueValidator(0.01, 'O preço deve ser maior que zero.')])
    ativo = models.BooleanField('Serviço ativo', default=True)

    class Meta:
        ordering = ['tipo']

    def __str__(self):
        return f'{self.get_tipo_display()} — R$ {self.preco} ({self.duracao} min)'


class Agendamento(models.Model):
    AGENDADO = 'AGENDADO'
    CANCELADO = 'CANCELADO'
    CONCLUIDO = 'CONCLUIDO'
    STATUS_CHOICES = [
        (AGENDADO, 'Agendado'),
        (CANCELADO, 'Cancelado'),
        (CONCLUIDO, 'Concluído'),
    ]

    cliente = models.ForeignKey(Cliente, on_delete=models.PROTECT, related_name='agendamentos')
    barbeiro = models.ForeignKey(Barbeiro, on_delete=models.PROTECT, related_name='agendamentos')
    servico = models.ForeignKey(Servico, on_delete=models.PROTECT, related_name='agendamentos')
    idagendamento = models.BigAutoField('Identificador', primary_key=True)
    data_agendamento = models.DateField('Data')
    horario = models.TimeField('Horário')
    observacao = models.TextField('Observação', max_length=200, blank=True)
    valor_total = models.DecimalField('Valor Total', max_digits=5, decimal_places=2)
    status = models.CharField('Situação', max_length=10, choices=STATUS_CHOICES, default=AGENDADO)

    class Meta:
        ordering = ['data_agendamento', 'horario']

    @property
    def inicio(self):
        return datetime.combine(self.data_agendamento, self.horario)

    @property
    def fim(self):
        return self.inicio + timedelta(minutes=self.servico.duracao)

    @property
    def is_futuro(self):
        return timezone.make_aware(self.inicio) > timezone.now()

    @property
    def pode_cancelar(self):
        return self.status == self.AGENDADO and self.is_futuro

    def __str__(self):
        return f'{self.cliente} — {self.servico.get_tipo_display()} em {self.data_agendamento:%d/%m/%Y} {self.horario:%H:%M}'


class Galeria(models.Model):
    barbeiro = models.ForeignKey(Barbeiro, on_delete=models.PROTECT, related_name='fotos')
    foto = StdImageField('Foto do Serviço', upload_to='fotos_servicos', variations={'thumb': (300, 300, True)})
    descricao = models.CharField('Descrição do Serviço', max_length=200)
    data = models.DateField('Data da publicação', auto_now_add=True)

    class Meta:
        ordering = ['-data', '-id']

    def __str__(self):
        return self.descricao
