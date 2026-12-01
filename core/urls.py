from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("painel/", views.painel, name="painel"),
    path("privacidade/", views.privacidade, name="privacidade"),
    path("acessibilidade/", views.acessibilidade, name="acessibilidade"),
]
