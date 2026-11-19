from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Agendamento, Barbeiro, Cliente, Galeria, Servico, Usuario


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    list_display = ('username', 'email', 'tipo_usuario', 'is_staff')
    list_filter = ('tipo_usuario', 'is_staff')
    fieldsets = UserAdmin.fieldsets + (('Perfil', {'fields': ('tipo_usuario',)}),)


@admin.register(Cliente)
class ClienteAdmin(admin.ModelAdmin):
    list_display = ('nome', 'cpf', 'telefone', 'email', 'usuario')
    search_fields = ('nome', 'cpf', 'email')


@admin.register(Barbeiro)
class BarbeiroAdmin(admin.ModelAdmin):
    list_display = ('nome', 'telefone', 'especialidade', 'usuario')


@admin.register(Servico)
class ServicoAdmin(admin.ModelAdmin):
    list_display = ('tipo', 'duracao', 'preco', 'ativo')
    list_filter = ('ativo',)


@admin.register(Agendamento)
class AgendamentoAdmin(admin.ModelAdmin):
    list_display = ('data_agendamento', 'horario', 'cliente', 'barbeiro', 'servico', 'valor_total', 'status')
    list_filter = ('status', 'barbeiro', 'data_agendamento')


@admin.register(Galeria)
class GaleriaAdmin(admin.ModelAdmin):
    list_display = ('descricao', 'barbeiro', 'data')
