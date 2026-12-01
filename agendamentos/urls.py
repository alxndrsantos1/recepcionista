from django.urls import path

from . import views

app_name = "agendamentos"

urlpatterns = [
    path("", views.lista, name="lista"),
    path("marcar/<int:servico_pk>/", views.escolher_horario, name="escolher_horario"),
    path("marcar/<int:servico_pk>/<int:horario_pk>/", views.confirmar_pedido, name="confirmar"),
    path("<int:pk>/", views.detalhe, name="detalhe"),
    path("<int:pk>/cancelar/", views.cancelar, name="cancelar"),
    path("<int:pk>/remarcar/", views.remarcar, name="remarcar"),
    path("<int:pk>/clinica/<str:acao>/", views.acao_da_clinica, name="acao_da_clinica"),
]
