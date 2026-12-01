from django.urls import path

from . import views

app_name = "assistente"

urlpatterns = [
    path("", views.conversa, name="conversa"),
    path("escrever/", views.escrever, name="escrever"),
    path("jeito/", views.mudar_jeito, name="mudar_jeito"),
]
