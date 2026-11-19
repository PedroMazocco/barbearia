import re
from datetime import datetime, timedelta

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.utils import timezone

from .models import Agendamento, Barbeiro, Cliente, Galeria, Servico, Usuario


def _somente_digitos(valor):
    return re.sub(r'\D', '', valor or '')


def _validar_telefone(valor):
    telefone = _somente_digitos(valor)
    if not 10 <= len(telefone) <= 13:
        raise forms.ValidationError('Informe um telefone válido com DDD (somente números).')
    return telefone


class CadastroUsuarioForm(UserCreationForm):
    #username único, confirmacao de senha e senha com hash pelo UserCreationForm.
    email = forms.EmailField(label='E-mail', required=True)
    tipo_usuario = forms.ChoiceField(label='Tipo de usuário', choices=Usuario.TIPO_USUARIO_CHOICES)

    class Meta:
        model = Usuario
        fields = ['username', 'email', 'tipo_usuario']


class ClienteForm(forms.ModelForm):
    class Meta:
        model = Cliente
        fields = ['cpf', 'nome', 'telefone', 'email', 'faixa_etaria', 'sexo']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            # CPF é a chave primária: não pode ser alterado após o cadastro.
            self.fields['cpf'].disabled = True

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
        return _validar_telefone(self.cleaned_data['telefone'])


class BarbeiroForm(forms.ModelForm):
    class Meta:
        model = Barbeiro
        fields = ['nome', 'telefone', 'especialidade']

    def clean_telefone(self):
        return _validar_telefone(self.cleaned_data['telefone'])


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
            raise forms.ValidationError('Não é possível agendar para uma data ou horário anterior ao momento atual.')
        fim = inicio + timedelta(minutes=servico.duracao)

        # Somente agendamentos ativos (AGENDADO) do mesmo dia podem gerar conflito.
        mesmo_dia = (Agendamento.objects
                     .filter(data_agendamento=data, status=Agendamento.AGENDADO)
                     .select_related('servico'))
        if self.instance.pk:
            mesmo_dia = mesmo_dia.exclude(pk=self.instance.pk)

        for outro in mesmo_dia.filter(barbeiro=barbeiro):
            if outro.inicio < fim and inicio < outro.fim:
                raise forms.ValidationError(
                    f'O barbeiro {barbeiro.nome} já possui um atendimento das '
                    f'{outro.inicio:%H:%M} às {outro.fim:%H:%M} nesta data. Escolha outro horário.')

        for outro in mesmo_dia.filter(cliente=self.cliente):
            if outro.inicio < fim and inicio < outro.fim:
                raise forms.ValidationError(
                    f'Você já possui um agendamento das {outro.inicio:%H:%M} às '
                    f'{outro.fim:%H:%M} nesta data (com {outro.barbeiro.nome}).')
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
