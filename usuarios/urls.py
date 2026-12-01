from django.urls import path

from . import views

app_name = "usuarios"

urlpatterns = [
    path("entrar/", views.EntrarView.as_view(), name="entrar"),
    path("sair/", views.SairView.as_view(), name="sair"),
    path("criar/", views.cadastro, name="cadastro"),
    # Meus dados (LGPD)
    path("meus-dados/", views.meus_dados, name="meus_dados"),
    path("meus-dados/baixar/", views.baixar_dados, name="baixar_dados"),
    path("senha/", views.trocar_senha, name="trocar_senha"),
    path("apagar/", views.excluir_conta, name="excluir_conta"),
    # Familiares autorizados
    path("familiares/", views.familiares, name="familiares"),
    path("familiares/pedir/", views.pedir_acesso, name="pedir_acesso"),
    path("familiares/<int:pk>/responder/", views.responder_pedido, name="responder_pedido"),
    path("familiares/<int:pk>/permissoes/", views.alterar_permissoes, name="alterar_permissoes"),
    path("familiares/<int:pk>/encerrar/", views.encerrar_autorizacao, name="encerrar_autorizacao"),
]
