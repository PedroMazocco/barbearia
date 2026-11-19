from django.urls import path

from . import views

urlpatterns = [
    # Público
    path('', views.inicio, name='inicio'),
    path('servicos/', views.servicos, name='servicos'),
    path('galeria/', views.galeria, name='galeria'),

    # Conta e perfil
    path('conta/cadastro/', views.cadastro_usuario, name='cadastro_usuario'),
    path('conta/sair/', views.sair, name='sair'),
    path('perfil/', views.meu_perfil, name='meu_perfil'),
    path('perfil/cadastrar/', views.cadastrar_perfil, name='cadastrar_perfil'),

    # Serviços (barbeiro)
    path('servicos/gerenciar/', views.gerenciar_servicos, name='gerenciar_servicos'),
    path('servicos/novo/', views.servico_form, name='novo_servico'),
    path('servicos/<int:pk>/editar/', views.servico_form, name='editar_servico'),
    path('servicos/<int:pk>/alternar/', views.alternar_servico, name='alternar_servico'),

    # Agendamentos
    path('agendamentos/', views.meus_agendamentos, name='meus_agendamentos'),
    path('agendamentos/novo/', views.novo_agendamento, name='novo_agendamento'),
    path('agendamentos/<int:pk>/cancelar/', views.cancelar_agendamento, name='cancelar_agendamento'),
    path('agendamentos/<int:pk>/concluir/', views.concluir_agendamento, name='concluir_agendamento'),
    path('agendamentos/<int:pk>/excluir/', views.excluir_agendamento, name='excluir_agendamento'),

    # Galeria (barbeiro)
    path('galeria/minhas/', views.minhas_fotos, name='minhas_fotos'),
    path('galeria/nova/', views.foto_form, name='nova_foto'),
    path('galeria/<int:pk>/editar/', views.foto_form, name='editar_foto'),
    path('galeria/<int:pk>/excluir/', views.excluir_foto, name='excluir_foto'),
]
