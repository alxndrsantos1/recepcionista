"""
Páginas das consultas: escolher horário, confirmar pedido, lista, detalhe,
cancelar, remarcar, ações da clínica e avisos.

As views só recebem o pedido, chamam as regras (agendamentos/regras.py) e
mostram o resultado. Nenhuma regra de negócio é escrita aqui.

Segurança: quando alguém tenta abrir uma consulta que não pode ver,
respondemos "página não encontrada" (404). Assim não revelamos nem que ela existe.
"""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from clinicas.models import Horario, Servico

from . import regras
from .forms import CancelarForm, MensagemForm, PedidoForm
from .models import Agendamento, Notificacao

MAXIMO_HORARIOS_NA_TELA = 60


def _servico_publico(pk):
    return get_object_or_404(
        Servico.objects.select_related("clinica", "especialidade"),
        pk=pk, ativo=True, clinica__aprovada=True,
    )


def _agendamento_visivel(usuario, pk):
    agendamento = get_object_or_404(
        Agendamento.objects.select_related(
            "paciente", "servico__clinica", "servico__especialidade", "horario__profissional", "criado_por",
        ),
        pk=pk,
    )
    if regras.papel_no_agendamento(usuario, agendamento) is None:
        raise Http404
    return agendamento


# ---------------------------------------------------------------------------
# Marcar
# ---------------------------------------------------------------------------

def escolher_horario(request, servico_pk):
    """Lista os horários livres de um serviço. Ver é livre; para pedir, precisa entrar."""
    servico = _servico_publico(servico_pk)
    profissionais = servico.profissionais.filter(ativo=True)
    profissional = None
    if request.GET.get("profissional"):
        profissional = profissionais.filter(pk=request.GET["profissional"]).first()
    livres = regras.sem_conflito_com(
        regras.horarios_livres(servico, profissional=profissional)[:MAXIMO_HORARIOS_NA_TELA], request.user,
    )
    return render(request, "agendamentos/escolher_horario.html", {
        "servico": servico,
        "dias": regras.agrupar_por_dia(livres),
        "profissionais": profissionais,
        "profissional": profissional,
    })


@login_required
def confirmar_pedido(request, servico_pk, horario_pk):
    servico = _servico_publico(servico_pk)
    horario = get_object_or_404(Horario.objects.select_related("profissional"), pk=horario_pk)
    origem = request.POST.get("origem") or request.GET.get("origem") or ""
    voltar = (
        f"{reverse('assistente:conversa')}?passo=horario&servico={servico.pk}"
        if origem == "assistente"
        else reverse("agendamentos:escolher_horario", args=[servico.pk])
    )

    if not request.user.pode_marcar_consultas:
        messages.error(request, "Contas de clínica e de administrador não marcam consultas.")
        return redirect("core:painel")

    pacientes = regras.pacientes_que_posso_agendar(request.user)
    if not pacientes.exists():
        messages.info(
            request,
            "Para marcar consultas por outra pessoa, ela precisa autorizar você primeiro. "
            "Peça acesso na página Familiares.",
        )
        return redirect("usuarios:familiares")

    # Antes de mostrar a confirmação, conferimos se o horário ainda serve.
    try:
        regras.validar_servico_e_horario(servico, horario)
        if horario.agendamento_ativo():
            raise regras.RegraDeAgendamento("Que pena: alguém acabou de reservar este horário. Escolha outro, por favor.")
    except regras.RegraDeAgendamento as erro:
        messages.error(request, str(erro))
        return redirect(voltar)

    if request.method == "POST":
        form = PedidoForm(request.POST, pacientes=pacientes, usuario=request.user)
        if form.is_valid():
            try:
                agendamento = regras.solicitar(
                    usuario=request.user,
                    paciente=form.cleaned_data["paciente"],
                    servico=servico,
                    horario=horario,
                    observacao=form.cleaned_data["observacao"],
                )
            except regras.RegraDeAgendamento as erro:
                messages.error(request, str(erro))
                return redirect(voltar)
            if origem == "assistente":
                return redirect(f"{reverse('assistente:conversa')}?passo=pronto&agendamento={agendamento.pk}")
            messages.success(request, "Pedido enviado! Agora a clínica precisa confirmar. Você verá o aviso aqui.")
            return redirect("agendamentos:detalhe", pk=agendamento.pk)
    else:
        form = PedidoForm(pacientes=pacientes, usuario=request.user)

    return render(request, "agendamentos/confirmar.html", {
        "servico": servico, "horario": horario, "form": form, "origem": origem, "voltar": voltar,
    })


# ---------------------------------------------------------------------------
# Ver
# ---------------------------------------------------------------------------

@login_required
def lista(request):
    usuario = request.user
    if not (usuario.eh_paciente or usuario.eh_familiar or usuario.eh_clinica):
        messages.info(request, "Administradores veem as consultas pelo painel /admin.")
        return redirect("core:painel")

    agora = timezone.now()
    ver = request.GET.get("ver", "proximas")
    consultas = regras.agendamentos_visiveis(usuario)
    if ver == "anteriores":
        consultas = consultas.filter(horario__inicio__lte=agora).order_by("-horario__inicio")
    elif ver == "pedidos" and usuario.eh_clinica:
        consultas = consultas.filter(status=Agendamento.Status.SOLICITADO, horario__inicio__gt=agora).order_by("horario__inicio")
    else:
        ver = "proximas"
        consultas = consultas.filter(horario__inicio__gt=agora).order_by("horario__inicio")

    pagina = Paginator(consultas, 15).get_page(request.GET.get("pagina"))
    return render(request, "agendamentos/lista.html", {"pagina": pagina, "ver": ver})


@login_required
def detalhe(request, pk):
    agendamento = _agendamento_visivel(request.user, pk)
    papel = regras.papel_no_agendamento(request.user, agendamento)
    return render(request, "agendamentos/detalhe.html", {
        "ag": agendamento,
        "papel": papel,
        "acoes": regras.acoes_permitidas(request.user, agendamento),
        "historico": agendamento.historico.select_related("autor"),
        "form_mensagem": MensagemForm(),
    })


# ---------------------------------------------------------------------------
# Mudar
# ---------------------------------------------------------------------------

@login_required
def cancelar(request, pk):
    agendamento = _agendamento_visivel(request.user, pk)
    if "cancelar" not in regras.acoes_permitidas(request.user, agendamento):
        messages.error(request, regras.MENSAGEM_SEM_PERMISSAO["cancelar"])
        return redirect("agendamentos:detalhe", pk=pk)
    if request.method == "POST":
        form = CancelarForm(request.POST)
        if form.is_valid():
            try:
                regras.cancelar(request.user, agendamento, form.cleaned_data["motivo"])
            except regras.RegraDeAgendamento as erro:
                messages.error(request, str(erro))
            else:
                messages.success(request, "Consulta cancelada. O horário ficou livre para outra pessoa.")
            return redirect("agendamentos:detalhe", pk=pk)
    else:
        form = CancelarForm()
    return render(request, "agendamentos/cancelar.html", {"ag": agendamento, "form": form})


@login_required
def remarcar(request, pk):
    agendamento = _agendamento_visivel(request.user, pk)
    if "remarcar" not in regras.acoes_permitidas(request.user, agendamento):
        messages.error(request, regras.MENSAGEM_SEM_PERMISSAO["remarcar"])
        return redirect("agendamentos:detalhe", pk=pk)

    escolhido = None
    horario_pk = request.POST.get("horario") or request.GET.get("horario")
    if horario_pk:
        escolhido = Horario.objects.filter(pk=horario_pk).select_related("profissional").first()

    if request.method == "POST" and escolhido:
        try:
            novo = regras.remarcar(request.user, agendamento, escolhido)
        except regras.RegraDeAgendamento as erro:
            messages.error(request, str(erro))
            return redirect("agendamentos:remarcar", pk=pk)
        messages.success(request, "Pronto! Pedimos o novo horário. Agora a clínica precisa confirmar.")
        return redirect("agendamentos:detalhe", pk=novo.pk)

    livres = list(regras.horarios_livres(agendamento.servico).exclude(pk=agendamento.horario_id)[:MAXIMO_HORARIOS_NA_TELA])
    # Esconde horários que batem com OUTRAS consultas do paciente (a atual será trocada).
    outras = Agendamento.objects.filter(
        paciente=agendamento.paciente, status__in=Agendamento.STATUS_ATIVOS,
    ).exclude(pk=agendamento.pk).values_list("horario__inicio", "horario__fim")
    livres = [h for h in livres if not any(i < h.fim and f > h.inicio for i, f in outras)]
    return render(request, "agendamentos/remarcar.html", {
        "ag": agendamento, "dias": regras.agrupar_por_dia(livres), "escolhido": escolhido,
    })


ACOES_DA_CLINICA = {
    "confirmar": (regras.confirmar, "Consulta confirmada. O paciente foi avisado."),
    "recusar": (regras.recusar, "Pedido recusado. O paciente foi avisado e o horário ficou livre."),
    "concluir": (lambda u, a, m="": regras.concluir(u, a), "Consulta registrada como realizada."),
}


@require_POST
@login_required
def acao_da_clinica(request, pk, acao):
    if acao not in ACOES_DA_CLINICA:
        raise Http404
    agendamento = _agendamento_visivel(request.user, pk)
    funcao, sucesso = ACOES_DA_CLINICA[acao]
    form = MensagemForm(request.POST)
    mensagem = form.cleaned_data["mensagem"] if form.is_valid() else ""
    try:
        funcao(request.user, agendamento, mensagem)
    except regras.RegraDeAgendamento as erro:
        messages.error(request, str(erro))
    else:
        messages.success(request, sucesso)
    destino = request.POST.get("voltar")
    if destino == "painel":
        return redirect("core:painel")
    return redirect("agendamentos:detalhe", pk=pk)


# ---------------------------------------------------------------------------
# Avisos
# ---------------------------------------------------------------------------

@login_required
def avisos(request):
    """Lista os avisos. Ao abrir a página, os novos passam a contar como lidos."""
    todos = request.user.notificacoes.all()[:50]
    lista_avisos = list(todos)
    novos = {n.pk for n in lista_avisos if not n.lida}
    if novos:
        Notificacao.objects.filter(pk__in=novos).update(lida=True)
    return render(request, "agendamentos/avisos.html", {"avisos": lista_avisos, "novos": novos})
