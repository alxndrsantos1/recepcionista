"""
Como os usuários aparecem no painel administrativo (/admin).

Adaptamos a tela padrão do Django porque nosso usuário não tem "username",
"first_name" e "last_name": tem e-mail, nome completo e tipo de conta.
"""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserChangeForm

from .forms import UsuarioCriacaoAdminForm
from .models import Autorizacao, Usuario


class UsuarioAlteracaoAdminForm(UserChangeForm):
    class Meta:
        model = Usuario
        fields = "__all__"


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    form = UsuarioAlteracaoAdminForm
    add_form = UsuarioCriacaoAdminForm

    list_display = ("nome", "email", "tipo", "is_active", "date_joined")
    list_filter = ("tipo", "is_active", "is_staff")
    search_fields = ("nome", "email")
    ordering = ("nome",)

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Dados pessoais", {"fields": ("nome", "telefone", "tipo", "personalidade")}),
        ("Privacidade (LGPD)", {"fields": ("termos_aceitos_em",)}),
        (
            "Permissões",
            {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")},
        ),
        ("Datas", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "nome", "tipo", "password1", "password2"),
            },
        ),
    )
    readonly_fields = ("last_login", "date_joined", "termos_aceitos_em")


@admin.register(Autorizacao)
class AutorizacaoAdmin(admin.ModelAdmin):
    list_display = ("familiar", "paciente", "parentesco", "status", "pode_agendar", "pode_cancelar", "pedida_em")
    list_filter = ("status",)
    search_fields = ("familiar__nome", "paciente__nome", "familiar__email", "paciente__email")
    readonly_fields = ("pedida_em", "respondida_em", "encerrada_em")
    raw_id_fields = ("paciente", "familiar")
