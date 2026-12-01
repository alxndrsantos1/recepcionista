"""
Mapa de endereços (URLs) do projeto.

Quando alguém abre um endereço no navegador, o Django procura aqui qual parte
do sistema deve responder. Cada app tem o seu próprio arquivo urls.py, que é
"incluído" abaixo.
"""
from django.contrib import admin
from django.urls import include, path

from agendamentos import views as agendamentos_views

admin.site.site_header = "A Recepcionista — Administração"
admin.site.site_title = "A Recepcionista"
admin.site.index_title = "Painel administrativo"

urlpatterns = [
    path("admin/", admin.site.urls),                    # painel administrativo
    path("conta/", include("usuarios.urls")),            # entrar, sair, criar conta, meus dados, familiares
    path("clinicas/", include("clinicas.urls")),         # lista pública e gestão da clínica
    path("consultas/", include("agendamentos.urls")),    # marcar, acompanhar, cancelar, remarcar
    path("assistente/", include("assistente.urls")),     # assistente virtual guiada
    path("avisos/", agendamentos_views.avisos, name="avisos"),
    path("", include("core.urls")),                      # página inicial e painel
]
