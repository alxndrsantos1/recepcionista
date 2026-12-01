"""
Páginas das clínicas.

Parte pública (qualquer pessoa vê):
- lista de clínicas com filtros;
- página de uma clínica, com serviços, profissionais e próximo horário livre;
- cadastro de uma nova clínica.

Parte de gestão (só a conta da própria clínica):
- dados da clínica, profissionais, serviços e horários.
Toda consulta ao banco da gestão filtra pela clínica de quem está logado.
Assim, uma clínica nunca vê nem altera os dados de outra.
"""
from datetime import datetime, time, timedelta

from django.contrib import messages
from django.contrib.auth import login
from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef, Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from agendamentos import regras
from agendamentos.models import Agendamento
from usuarios.decoradores import somente
from usuarios.models import Usuario

from .agenda import gerar_horarios
from .forms import (
    AbrirHorariosForm,
    BuscaClinicasForm,
    CadastroClinicaForm,
    ClinicaForm,
    ProfissionalForm,
    ServicoForm,
    segunda_da_semana,
)
from .models import Clinica, Horario, Profissional, Servico

so_clinica = somente(Usuario.Tipo.CLINICA)


# ---------------------------------------------------------------------------
# Parte pública
# ---------------------------------------------------------------------------

def lista(request):
    form = BuscaClinicasForm(request.GET or None)
    servicos_ativos = Prefetch("servicos", queryset=Servico.objects.filter(ativo=True).select_related("especialidade"))
    clinicas = Clinica.objects.visiveis().prefetch_related(servicos_ativos)
    if form.is_valid():
        dados = form.cleaned_data
        if dados["busca"]:
            clinicas = clinicas.filter(nome__icontains=dados["busca"].strip())
        if dados["especialidade"]:
            clinicas = clinicas.filter(servicos__especialidade=dados["especialidade"], servicos__ativo=True)
        if dados["cidade"]:
            clinicas = clinicas.filter(cidade=dados["cidade"])
        if dados["modalidade"]:
            clinicas = clinicas.filter(servicos__modalidade=dados["modalidade"], servicos__ativo=True)
    clinicas = clinicas.distinct().order_by("nome")
    pagina = Paginator(clinicas, 10).get_page(request.GET.get("pagina"))
    filtros_ativos = bool(request.GET and any(v for k, v in request.GET.items() if k != "pagina"))
    return render(request, "clinicas/lista.html", {
        "form": form, "pagina": pagina, "filtros_ativos": filtros_ativos,
        "consulta_sem_pagina": _consulta_sem_pagina(request),
    })


def _consulta_sem_pagina(request):
    copia = request.GET.copy()
    copia.pop("pagina", None)
    return copia.urlencode()


def detalhe(request, pk):
    clinica = get_object_or_404(Clinica, pk=pk)
    eh_dona = request.user.is_authenticated and clinica.responsavel_id == request.user.pk
    if not clinica.aprovada and not eh_dona:
        # Clínica ainda não aprovada: para o público, é como se não existisse.
        return render(request, "404.html", status=404)

    servicos = []
    for servico in clinica.servicos.filter(ativo=True).select_related("especialidade").prefetch_related("profissionais"):
        servicos.append({"servico": servico, "proximo": regras.horarios_livres(servico).first()})
    profissionais = clinica.profissionais.filter(ativo=True).select_related("especialidade")
    return render(request, "clinicas/detalhe.html", {
        "clinica": clinica, "servicos": servicos, "profissionais": profissionais, "eh_dona": eh_dona,
    })


def cadastrar(request):
    if request.user.is_authenticated:
        return redirect("core:painel")
    if request.method == "POST":
        form = CadastroClinicaForm(request.POST)
        if form.is_valid():
            usuario = form.save()
            login(request, usuario, backend="usuarios.seguranca.BackendComLimiteDeTentativas")
            messages.success(
                request,
                "Clínica cadastrada! Agora cadastre profissionais, serviços e horários. "
                "Ela aparece para os pacientes depois que o administrador aprovar.",
            )
            return redirect("core:painel")
    else:
        form = CadastroClinicaForm()
    return render(request, "clinicas/cadastrar.html", {"form": form})


# ---------------------------------------------------------------------------
# Gestão (só a conta da própria clínica)
# ---------------------------------------------------------------------------

def minha_clinica(usuario):
    return Clinica.objects.filter(responsavel=usuario).first()


def _exigir_clinica(request):
    clinica = minha_clinica(request.user)
    if clinica is None:
        messages.info(request, "Antes de continuar, preencha os dados da sua clínica.")
    return clinica


@so_clinica
def dados(request):
    clinica = minha_clinica(request.user)
    if request.method == "POST":
        form = ClinicaForm(request.POST, instance=clinica)
        if form.is_valid():
            nova = form.save(commit=False)
            if clinica is None:  # conta criada pelo /admin sem clínica
                nova.responsavel = request.user
            nova.save()
            messages.success(request, "Dados da clínica salvos.")
            return redirect("clinicas:dados")
    else:
        form = ClinicaForm(instance=clinica)
    return render(request, "clinicas/gestao/dados.html", {"form": form, "clinica": clinica})


@so_clinica
def profissionais(request):
    clinica = _exigir_clinica(request)
    if clinica is None:
        return redirect("clinicas:dados")
    lista_profissionais = clinica.profissionais.select_related("especialidade").order_by("-ativo", "nome")
    return render(request, "clinicas/gestao/profissionais.html", {"clinica": clinica, "profissionais": lista_profissionais})


@so_clinica
def profissional_form(request, pk=None):
    clinica = _exigir_clinica(request)
    if clinica is None:
        return redirect("clinicas:dados")
    profissional = get_object_or_404(Profissional, pk=pk, clinica=clinica) if pk else None
    if request.method == "POST":
        form = ProfissionalForm(request.POST, instance=profissional)
        if form.is_valid():
            novo = form.save(commit=False)
            novo.clinica = clinica
            novo.save()
            messages.success(request, f"{novo.nome} foi salvo(a).")
            return redirect("clinicas:profissionais")
    else:
        form = ProfissionalForm(instance=profissional)
    return render(request, "clinicas/gestao/profissional_form.html", {"form": form, "profissional": profissional})


@so_clinica
def servicos(request):
    clinica = _exigir_clinica(request)
    if clinica is None:
        return redirect("clinicas:dados")
    lista_servicos = clinica.servicos.select_related("especialidade").prefetch_related("profissionais").order_by("-ativo", "nome")
    return render(request, "clinicas/gestao/servicos.html", {"clinica": clinica, "servicos": lista_servicos})


@so_clinica
def servico_form(request, pk=None):
    clinica = _exigir_clinica(request)
    if clinica is None:
        return redirect("clinicas:dados")
    if not clinica.profissionais.filter(ativo=True).exists():
        messages.info(request, "Cadastre pelo menos um profissional antes de criar um serviço.")
        return redirect("clinicas:profissional_novo")
    servico = get_object_or_404(Servico, pk=pk, clinica=clinica) if pk else None
    if request.method == "POST":
        form = ServicoForm(request.POST, instance=servico, clinica=clinica)
        if form.is_valid():
            novo = form.save(commit=False)
            novo.clinica = clinica
            novo.save()
            form.save_m2m()
            messages.success(request, f"Serviço “{novo.nome}” salvo.")
            return redirect("clinicas:servicos")
    else:
        form = ServicoForm(instance=servico, clinica=clinica)
    return render(request, "clinicas/gestao/servico_form.html", {"form": form, "servico": servico})


@so_clinica
def horarios(request):
    """Agenda da semana: cada horário com a situação (livre, reservado, bloqueado)."""
    clinica = _exigir_clinica(request)
    if clinica is None:
        return redirect("clinicas:dados")

    hoje = timezone.localdate()
    try:
        semana = segunda_da_semana(datetime.strptime(request.GET.get("semana", ""), "%Y-%m-%d").date())
    except ValueError:
        semana = segunda_da_semana(hoje)
    fim_semana = semana + timedelta(days=7)

    profissionais_ativos = clinica.profissionais.order_by("-ativo", "nome")
    escolhido = None
    if request.GET.get("profissional"):
        escolhido = profissionais_ativos.filter(pk=request.GET.get("profissional")).first()

    fuso = timezone.get_current_timezone()
    inicio_dt = timezone.make_aware(datetime.combine(semana, time.min), fuso)
    fim_dt = timezone.make_aware(datetime.combine(fim_semana, time.min), fuso)

    ativo = Agendamento.objects.filter(horario=OuterRef("pk"), status__in=Agendamento.STATUS_ATIVOS)
    qs = (
        Horario.objects.filter(profissional__clinica=clinica, inicio__gte=inicio_dt, inicio__lt=fim_dt)
        .select_related("profissional")
        .annotate(reservado=Exists(ativo))
        .order_by("inicio", "profissional__nome")
    )
    if escolhido:
        qs = qs.filter(profissional=escolhido)

    reservas = {
        a.horario_id: a
        for a in Agendamento.objects.filter(horario__in=qs, status__in=Agendamento.STATUS_ATIVOS).select_related("paciente", "servico")
    }
    lista_horarios = list(qs)
    for h in lista_horarios:
        h.reserva = reservas.get(h.pk)

    return render(request, "clinicas/gestao/horarios.html", {
        "clinica": clinica,
        "dias": regras.agrupar_por_dia(lista_horarios),
        "semana": semana,
        "semana_fim": fim_semana - timedelta(days=1),
        "semana_anterior": semana - timedelta(days=7),
        "semana_seguinte": fim_semana,
        "profissionais": profissionais_ativos,
        "escolhido": escolhido,
        "agora": timezone.now(),
    })


@so_clinica
def abrir_horarios(request):
    clinica = _exigir_clinica(request)
    if clinica is None:
        return redirect("clinicas:dados")
    if not clinica.profissionais.filter(ativo=True).exists():
        messages.info(request, "Cadastre pelo menos um profissional antes de abrir horários.")
        return redirect("clinicas:profissional_novo")

    if request.method == "POST":
        form = AbrirHorariosForm(request.POST, clinica=clinica)
        if form.is_valid():
            dados_form = form.cleaned_data
            criados, pulados = gerar_horarios(
                dados_form["profissional"],
                data_inicio=dados_form["data_inicio"], data_fim=dados_form["data_fim"],
                dias_semana=dados_form["dias_semana"],
                hora_inicio=dados_form["hora_inicio"], hora_fim=dados_form["hora_fim"],
                duracao_minutos=dados_form["duracao_minutos"], pausa_minutos=dados_form["pausa_minutos"],
            )
            texto = f"{criados} horário(s) aberto(s) para {dados_form['profissional'].nome}."
            if pulados:
                texto += f" {pulados} não foram criados porque já havia horário nesse momento."
            messages.success(request, texto)
            return redirect(
                f"{reverse('clinicas:horarios')}?semana={segunda_da_semana(dados_form['data_inicio']):%Y-%m-%d}"
                f"&profissional={dados_form['profissional'].pk}"
            )
    else:
        form = AbrirHorariosForm(clinica=clinica)
    return render(request, "clinicas/gestao/abrir_horarios.html", {"form": form})


@require_POST
@so_clinica
def horario_acao(request, pk, acao):
    """Bloquear, desbloquear ou apagar um horário da própria clínica."""
    clinica = minha_clinica(request.user)
    horario = get_object_or_404(Horario, pk=pk, profissional__clinica=clinica)
    voltar = request.POST.get("voltar") or ""
    destino = reverse("clinicas:horarios") + (f"?{voltar}" if voltar.startswith("semana=") else "")

    if acao == "bloquear":
        if horario.agendamento_ativo():
            messages.error(request, "Este horário tem uma consulta. Cancele a consulta antes de bloquear.")
        else:
            horario.bloqueado = True
            horario.save(update_fields=["bloqueado"])
            messages.success(request, "Horário bloqueado. Ele não aparece mais para os pacientes.")
    elif acao == "liberar":
        horario.bloqueado = False
        horario.save(update_fields=["bloqueado"])
        messages.success(request, "Horário liberado.")
    elif acao == "apagar":
        if horario.agendamentos.exists():
            messages.error(request, "Este horário já teve pedidos de consulta e fica guardado no histórico. Você pode bloqueá-lo.")
        else:
            horario.delete()
            messages.success(request, "Horário apagado.")
    return redirect(destino)


def contexto_painel(usuario):
    """Informações do painel da clínica (usado por core.views.painel)."""
    clinica = minha_clinica(usuario)
    if clinica is None:
        return {"clinica": None}
    agora = timezone.now()
    da_clinica = Agendamento.objects.filter(servico__clinica=clinica).select_related(
        "paciente", "servico", "horario", "horario__profissional",
    )
    inicio_hoje = timezone.localtime(agora).replace(hour=0, minute=0, second=0, microsecond=0)
    return {
        "clinica": clinica,
        "pedidos": da_clinica.filter(status=Agendamento.Status.SOLICITADO, horario__inicio__gt=agora)[:20],
        "hoje": da_clinica.filter(
            status__in=[Agendamento.Status.CONFIRMADO, Agendamento.Status.CONCLUIDO],
            horario__inicio__gte=inicio_hoje, horario__inicio__lt=inicio_hoje + timedelta(days=1),
        ),
        "proximas": da_clinica.filter(status=Agendamento.Status.CONFIRMADO, horario__inicio__gte=inicio_hoje + timedelta(days=1))[:8],
        "para_concluir": da_clinica.filter(status=Agendamento.Status.CONFIRMADO, horario__inicio__lte=agora).count(),
        "faltando": {
            "profissionais": not clinica.profissionais.filter(ativo=True).exists(),
            "servicos": not clinica.servicos.filter(ativo=True).exists(),
            "horarios": not Horario.objects.filter(profissional__clinica=clinica, inicio__gt=agora).exists(),
        },
        "horarios_livres": Horario.objects.filter(
            profissional__clinica=clinica, inicio__gt=agora, bloqueado=False,
        ).exclude(Q(agendamentos__status__in=Agendamento.STATUS_ATIVOS)).count(),
    }
