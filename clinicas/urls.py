from django.urls import path

from . import views

app_name = "clinicas"

urlpatterns = [
    # Parte pública
    path("", views.lista, name="lista"),
    path("<int:pk>/", views.detalhe, name="detalhe"),
    path("cadastrar/", views.cadastrar, name="cadastrar"),
    # Gestão da clínica (só a conta da própria clínica)
    path("gestao/dados/", views.dados, name="dados"),
    path("gestao/profissionais/", views.profissionais, name="profissionais"),
    path("gestao/profissionais/novo/", views.profissional_form, name="profissional_novo"),
    path("gestao/profissionais/<int:pk>/", views.profissional_form, name="profissional_editar"),
    path("gestao/servicos/", views.servicos, name="servicos"),
    path("gestao/servicos/novo/", views.servico_form, name="servico_novo"),
    path("gestao/servicos/<int:pk>/", views.servico_form, name="servico_editar"),
    path("gestao/horarios/", views.horarios, name="horarios"),
    path("gestao/horarios/abrir/", views.abrir_horarios, name="abrir_horarios"),
    path(
        "gestao/horarios/<int:pk>/<str:acao>/",
        views.horario_acao,
        name="horario_acao",
    ),
]
