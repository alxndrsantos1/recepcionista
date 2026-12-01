"""Como os agendamentos aparecem no painel administrativo (/admin)."""
from django.contrib import admin

from .models import Agendamento, HistoricoAgendamento, Notificacao


class HistoricoInline(admin.TabularInline):
    model = HistoricoAgendamento
    extra = 0
    can_delete = False
    readonly_fields = ("status_anterior", "status_novo", "autor", "observacao", "criado_em")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Agendamento)
class AgendamentoAdmin(admin.ModelAdmin):
    """No /admin os agendamentos são só para CONSULTA. Mudanças de status devem
    ser feitas pelo site, para que as regras, o histórico e os avisos funcionem."""

    list_display = ("paciente", "servico", "horario", "status", "criado_em")
    list_filter = ("status", "servico__clinica")
    search_fields = ("paciente__nome", "paciente__email", "servico__nome")
    readonly_fields = [f.name for f in Agendamento._meta.fields]
    inlines = [HistoricoInline]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Notificacao)
class NotificacaoAdmin(admin.ModelAdmin):
    list_display = ("usuario", "texto", "lida", "criada_em")
    list_filter = ("lida",)
    search_fields = ("usuario__nome", "texto")
    raw_id_fields = ("usuario", "agendamento")
