"""
Páginas gerais: início, painel (um para cada tipo de conta) e privacidade.
"""
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone

from agendamentos import regras
from agendamentos.models import Agendamento
from usuarios.models import Autorizacao


def saudacao_do_momento():
    """Devolve "Bom dia", "Boa tarde" ou "Boa noite" pelo horário de Brasília."""
    hora = timezone.localtime().hour
    if 5 <= hora < 12:
        return "Bom dia"
    if 12 <= hora < 18:
        return "Boa tarde"
    return "Boa noite"


def home(request):
    return render(request, "core/home.html", {"saudacao": saudacao_do_momento()})


def _painel_paciente(usuario):
    agora = timezone.now()
    minhas = regras.agendamentos_visiveis(usuario)
    return {
        "proximas": minhas.filter(horario__inicio__gt=agora, status__in=Agendamento.STATUS_ATIVOS).order_by("horario__inicio")[:5],
        "pedidos_familiares": usuario.autorizacoes_dadas.filter(status=Autorizacao.Status.PENDENTE).select_related("familiar"),
        "familiares_ativos": usuario.autorizacoes_dadas.filter(status=Autorizacao.Status.ATIVA).select_related("familiar"),
        "avisos_recentes": usuario.notificacoes.filter(lida=False)[:4],
    }


def _painel_familiar(usuario):
    agora = timezone.now()
    acompanhados = []
    for aut in usuario.autorizacoes_recebidas.filter(status=Autorizacao.Status.ATIVA).select_related("paciente"):
        consultas = (
            regras.agendamentos_visiveis(usuario)
            .filter(paciente=aut.paciente, horario__inicio__gt=agora, status__in=Agendamento.STATUS_ATIVOS)
            .order_by("horario__inicio")[:4]
        )
        acompanhados.append({"autorizacao": aut, "consultas": consultas})
    return {
        "acompanhados": acompanhados,
        "pendentes": usuario.autorizacoes_recebidas.filter(status=Autorizacao.Status.PENDENTE).select_related("paciente"),
        "avisos_recentes": usuario.notificacoes.filter(lida=False)[:4],
    }


def _painel_admin():
    from clinicas.models import Clinica  # import local: só o administrador usa

    return {
        "clinicas_aguardando": Clinica.objects.filter(aprovada=False).select_related("responsavel"),
        "totais": {
            "clinicas": Clinica.objects.filter(aprovada=True).count(),
            "consultas_ativas": Agendamento.objects.filter(status__in=Agendamento.STATUS_ATIVOS, horario__inicio__gt=timezone.now()).count(),
        },
    }


@login_required  # só quem entrou na conta vê o painel; os outros vão para o login
def painel(request):
    from clinicas.views import contexto_painel  # import local evita importação circular

    usuario = request.user
    contexto = {"saudacao": saudacao_do_momento()}
    if usuario.eh_clinica:
        contexto.update(contexto_painel(usuario))
        modelo = "core/painel_clinica.html"
    elif usuario.eh_familiar:
        contexto.update(_painel_familiar(usuario))
        modelo = "core/painel_familiar.html"
    elif usuario.eh_paciente:
        contexto.update(_painel_paciente(usuario))
        modelo = "core/painel_paciente.html"
    else:
        contexto.update(_painel_admin())
        modelo = "core/painel_admin.html"
    return render(request, modelo, contexto)


def privacidade(request):
    return render(request, "core/privacidade.html")


def acessibilidade(request):
    return render(request, "core/acessibilidade.html")


def erro_csrf(request, reason=""):
    """Página amigável quando o formulário expirou (proteção CSRF)."""
    return render(request, "403_csrf.html", status=403)
