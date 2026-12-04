import re
from datetime import datetime, timedelta

from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import UserCreationForm
from django.utils import timezone

from .models import Agendamento, Barbeiro, Cliente, Galeria, Servico, Usuario


def _somente_digitos(valor):
    return re.sub(r'\D', '', valor or '')


def _formatar_cpf(valor):
    digitos = _somente_digitos(valor)[:11]
    if len(digitos) <= 3:
        return digitos
    if len(digitos) <= 6:
        return f'{digitos[:3]}.{digitos[3:]}'
    if len(digitos) <= 9:
        return f'{digitos[:3]}.{digitos[3:6]}.{digitos[6:]}'
    return f'{digitos[:3]}.{digitos[3:6]}.{digitos[6:9]}-{digitos[9:]}'


def _campo_cpf():
    return forms.CharField(
        label='CPF',
        max_length=14,
        widget=forms.TextInput(attrs={
            'placeholder': '000.000.000-00',
            'inputmode': 'numeric',
            'data-mask': 'cpf',
        }),
    )


def _formatar_telefone(valor):
    digitos = _somente_digitos(valor)[:11]
    if not digitos:
        return ''
    if len(digitos) <= 2:
        return f'({digitos}'
    if len(digitos) <= 6:
        return f'({digitos[:2]}) {digitos[2:]}'
    if len(digitos) <= 10:
        return f'({digitos[:2]}) {digitos[2:6]}-{digitos[6:]}'
    return f'({digitos[:2]}) {digitos[2:7]}-{digitos[7:]}'


def _campo_telefone():
    return forms.CharField(
        label='Telefone',
        max_length=15,
        widget=forms.TextInput(attrs={
            'type': 'tel',
            'placeholder': '(49) 99999-9999',
            'inputmode': 'numeric',
            'autocomplete': 'tel',
            'data-mask': 'telefone',
        }),
    )


def _validar_telefone(valor):
    telefone = _somente_digitos(valor)
    if not 10 <= len(telefone) <= 13:
        raise forms.ValidationError('Informe um telefone válido com DDD (ex.: (49) 99999-9999).')
    return telefone


class CadastroUsuarioForm(UserCreationForm):
    # username único, confirmação de senha e senha com hash pelo UserCreationForm.
    email = forms.EmailField(label='E-mail', required=True)
    tipo_usuario = forms.ChoiceField(label='Tipo de usuário', choices=Usuario.TIPO_USUARIO_CHOICES)

    class Meta:
        model = Usuario
        fields = ['username', 'email', 'tipo_usuario']

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if (Usuario.objects.filter(email__iexact=email).exists()
                or Cliente.objects.filter(email__iexact=email).exists()):
            raise forms.ValidationError('Já existe um usuário cadastrado com este e-mail.')
        return email

    def _post_clean(self):
        # Associa erros de força da senha ao campo "Senha" (password1), em vez de apenas password2.
        super(UserCreationForm, self)._post_clean()
        password = self.cleaned_data.get('password1')
        if password:
            try:
                password_validation.validate_password(password, self.instance)
            except forms.ValidationError as error:
                self.add_error('password1', error)


class ClienteForm(forms.ModelForm):
    cpf = _campo_cpf()
    telefone = _campo_telefone()

    class Meta:
        model = Cliente
        fields = ['cpf', 'nome', 'telefone', 'email', 'faixa_etaria', 'sexo']

    def __init__(self, *args, usuario=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.usuario = usuario or (self.instance.usuario if self.instance.usuario_id else None)
        if self.instance.pk:
            # CPF é a chave primária: não pode ser alterado após o cadastro.
            self.fields['cpf'].disabled = True
            if self.instance.cpf:
                self.initial['cpf'] = _formatar_cpf(self.instance.cpf)
            if self.instance.telefone:
                self.initial['telefone'] = _formatar_telefone(self.instance.telefone)

    def clean_cpf(self):
        if self.instance.pk:
            return self.instance.cpf
        cpf = _somente_digitos(self.cleaned_data['cpf'])
        if len(cpf) != 11:
            raise forms.ValidationError('O CPF deve conter 11 dígitos.')
        if Cliente.objects.filter(cpf=cpf).exists():
            raise forms.ValidationError('Já existe um cliente cadastrado com este CPF.')
        return cpf

    def clean_telefone(self):
        telefone = _validar_telefone(self.cleaned_data['telefone'])
        qs = Cliente.objects.filter(telefone=telefone)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError('Já existe um cliente cadastrado com este telefone.')
        return telefone

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        qs_cliente = Cliente.objects.filter(email__iexact=email)
        if self.instance.pk:
            qs_cliente = qs_cliente.exclude(pk=self.instance.pk)
        if qs_cliente.exists():
            raise forms.ValidationError('Já existe um cliente cadastrado com este e-mail.')
        qs_usuario = Usuario.objects.filter(email__iexact=email)
        if self.usuario and self.usuario.pk:
            qs_usuario = qs_usuario.exclude(pk=self.usuario.pk)
        if qs_usuario.exists():
            raise forms.ValidationError('Já existe um usuário cadastrado com este e-mail.')
        return email


class BarbeiroForm(forms.ModelForm):
    telefone = _campo_telefone()

    class Meta:
        model = Barbeiro
        fields = ['nome', 'telefone', 'especialidade']

    def __init__(self, *args, usuario=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.usuario = usuario or (self.instance.usuario if self.instance.usuario_id else None)
        if self.instance.pk and self.instance.telefone:
            self.initial['telefone'] = _formatar_telefone(self.instance.telefone)

    def clean_telefone(self):
        telefone = _validar_telefone(self.cleaned_data['telefone'])
        qs = Barbeiro.objects.filter(telefone=telefone)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError('Já existe um barbeiro cadastrado com este telefone.')
        return telefone


class ServicoForm(forms.ModelForm):
    class Meta:
        model = Servico
        fields = ['tipo', 'duracao', 'preco', 'ativo']


class AgendamentoForm(forms.ModelForm):
    servico = forms.ModelChoiceField(
        label='Serviço',
        queryset=Servico.objects.filter(ativo=True),
        error_messages={'invalid_choice': 'Serviço indisponível para agendamento.'},
    )

    class Meta:
        model = Agendamento
        fields = ['servico', 'barbeiro', 'data_agendamento', 'horario', 'observacao']
        widgets = {
            'data_agendamento': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'horario': forms.TimeInput(attrs={'type': 'time'}, format='%H:%M'),
            'observacao': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, cliente, **kwargs):
        super().__init__(*args, **kwargs)
        self.cliente = cliente
        self.instance.cliente = cliente

    def clean(self):
        dados = super().clean()
        servico = dados.get('servico')
        barbeiro = dados.get('barbeiro')
        data = dados.get('data_agendamento')
        horario = dados.get('horario')
        if not all([servico, barbeiro, data, horario]):
            return dados

        inicio = datetime.combine(data, horario)
        if timezone.make_aware(inicio) <= timezone.now():
            campo = 'data_agendamento' if data < timezone.localdate() else 'horario'
            self.add_error(
                campo,
                'Não é possível agendar para uma data ou horário anterior ao momento atual.',
            )
            return dados
        
        fim = inicio + timedelta(minutes=servico.duracao)

        # Somente agendamentos ativos (AGENDADO) do mesmo dia podem gerar conflito.
        mesmo_dia = (Agendamento.objects
                     .filter(data_agendamento=data, status=Agendamento.AGENDADO)
                     .select_related('servico'))
        if self.instance.pk:
            mesmo_dia = mesmo_dia.exclude(pk=self.instance.pk)

        for outro in mesmo_dia.filter(barbeiro=barbeiro):
            if outro.inicio < fim and inicio < outro.fim:
                self.add_error(
                    'horario',
                    f'O barbeiro {barbeiro.nome} já possui um atendimento das '
                    f'{outro.inicio:%H:%M} às {outro.fim:%H:%M} nesta data. Escolha outro horário.',
                )
                return dados

        for outro in mesmo_dia.filter(cliente=self.cliente):
            if outro.inicio < fim and inicio < outro.fim:
                self.add_error(
                    'horario',
                    f'Você já possui um agendamento das {outro.inicio:%H:%M} às '
                    f'{outro.fim:%H:%M} nesta data (com {outro.barbeiro.nome}).',
                )
                return dados
        return dados

    def save(self, commit=True):
        agendamento = super().save(commit=False)
        agendamento.cliente = self.cliente
        agendamento.valor_total = agendamento.servico.preco
        agendamento.status = Agendamento.AGENDADO
        if commit:
            agendamento.save()
        return agendamento


class GaleriaForm(forms.ModelForm):
    class Meta:
        model = Galeria
        fields = ['foto', 'descricao']
