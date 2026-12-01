"""Como as clínicas aparecem no painel administrativo (/admin)."""
from django.contrib import admin, messages

from .models import Clinica, Especialidade, Horario, Profissional, Servico


@admin.register(Especialidade)
class EspecialidadeAdmin(admin.ModelAdmin):
    list_display = ("nome", "descricao")
    search_fields = ("nome", "palavras_chave")


class ProfissionalInline(admin.TabularInline):
    model = Profissional
    extra = 0
    fields = ("nome", "registro", "especialidade", "ativo")


@admin.register(Clinica)
class ClinicaAdmin(admin.ModelAdmin):
    list_display = ("nome", "cidade", "uf", "responsavel", "aprovada", "demonstracao", "criada_em")
    list_filter = ("aprovada", "demonstracao", "uf")
    list_editable = ("aprovada",)
    search_fields = ("nome", "cidade", "responsavel__email")
    raw_id_fields = ("responsavel",)
    inlines = [ProfissionalInline]
    actions = ["aprovar", "suspender"]

    @admin.action(description="Aprovar as clínicas selecionadas (passam a aparecer para os pacientes)")
    def aprovar(self, request, queryset):
        total = queryset.update(aprovada=True)
        self.message_user(request, f"{total} clínica(s) aprovada(s).", messages.SUCCESS)

    @admin.action(description="Suspender as clínicas selecionadas (deixam de aparecer)")
    def suspender(self, request, queryset):
        total = queryset.update(aprovada=False)
        self.message_user(request, f"{total} clínica(s) suspensa(s).", messages.WARNING)


@admin.register(Profissional)
class ProfissionalAdmin(admin.ModelAdmin):
    list_display = ("nome", "registro", "especialidade", "clinica", "ativo")
    list_filter = ("ativo", "especialidade")
    search_fields = ("nome", "registro", "clinica__nome")


@admin.register(Servico)
class ServicoAdmin(admin.ModelAdmin):
    list_display = ("nome", "clinica", "especialidade", "duracao_minutos", "modalidade", "preco", "ativo")
    list_filter = ("ativo", "modalidade", "especialidade")
    search_fields = ("nome", "clinica__nome")
    filter_horizontal = ("profissionais",)


@admin.register(Horario)
class HorarioAdmin(admin.ModelAdmin):
    list_display = ("inicio", "fim", "profissional", "bloqueado")
    list_filter = ("bloqueado", "profissional__clinica")
    date_hierarchy = "inicio"
    raw_id_fields = ("profissional",)
