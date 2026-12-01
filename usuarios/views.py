"""
Views de conta: entrar, sair, criar conta, meus dados (LGPD) e familiares.

Uma "view" é a função (ou classe) que recebe o pedido do navegador e decide
o que devolver: uma página, um redirecionamento ou um erro.
"""
import json

from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from agendamentos import regras
from agendamentos.models import Agendamento, Notificacao

from .decoradores import somente
from .forms import (
    CadastroForm,
    EntrarForm,
    ExcluirContaForm,
    MeusDadosForm,
    PedidoAcessoForm,
    PermissoesForm,
    TrocarSenhaForm,
)
from .models import Autorizacao, Usuario


def _destino_seguro(request, padrao="core:painel"):
    """Só aceita "voltar para" endereços do nosso próprio site (evita redirecionamento malicioso)."""
    destino = request.POST.get("next") or request.GET.get("next")
    if destino and url_has_allowed_host_and_scheme(destino, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return destino
    return None


class EntrarView(LoginView):
    """Usa a tela de login pronta do Django, com o nosso formulário e página."""

    template_name = "usuarios/login.html"
    authentication_form = EntrarForm
    redirect_authenticated_user = True  # quem já entrou vai direto ao painel


class SairView(LogoutView):
    """Encerra a sessão. Por segurança, só aceita pedidos POST (um botão)."""


def cadastro(request):
    if request.user.is_authenticated:
        return redirect("core:painel")

    destino = _destino_seguro(request)
    if request.method == "POST":
        # A pessoa enviou o formulário: validamos os dados no servidor.
        form = CadastroForm(request.POST)
        if form.is_valid():
            usuario = form.save()
            login(request, usuario, backend="usuarios.seguranca.BackendComLimiteDeTentativas")
            messages.success(
                request,
                f"Conta criada. Que bom ter você aqui, {usuario.get_short_name()}!",
            )
            if usuario.eh_familiar and not destino:
                return redirect("usuarios:familiares")
            return redirect(destino or "core:painel")
    else:
        # A pessoa só abriu a página: mostramos o formulário vazio.
        form = CadastroForm()

    return render(request, "usuarios/cadastro.html", {"form": form, "next": destino or ""})


# ---------------------------------------------------------------------------
# Meus dados (LGPD: ver, corrigir, baixar e apagar)
# ---------------------------------------------------------------------------

@login_required
def meus_dados(request):
    if request.method == "POST":
        form = MeusDadosForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            request.session["personalidade"] = form.cleaned_data["personalidade"]
            messages.success(request, "Seus dados foram atualizados.")
            return redirect("usuarios:meus_dados")
    else:
        form = MeusDadosForm(instance=request.user)
    return render(request, "usuarios/meus_dados.html", {"form": form})


@login_required
def trocar_senha(request):
    if request.method == "POST":
        form = TrocarSenhaForm(request.user, request.POST)
        if form.is_valid():
            usuario = form.save()
            update_session_auth_hash(request, usuario)  # continua logado depois de trocar
            messages.success(request, "Senha trocada com sucesso.")
            return redirect("usuarios:meus_dados")
    else:
        form = TrocarSenhaForm(request.user)
    return render(request, "usuarios/trocar_senha.html", {"form": form})


def _dados_da_pessoa(usuario):
    """Tudo o que o sistema guarda sobre a pessoa, num formato simples (JSON)."""
    def data(valor):
        return timezone.localtime(valor).isoformat() if valor else None

    dados = {
        "gerado_em": data(timezone.now()),
        "conta": {
            "nome": usuario.nome,
            "email": usuario.email,
            "telefone": usuario.telefone,
            "tipo_de_conta": usuario.get_tipo_display(),
            "criada_em": data(usuario.date_joined),
            "ultimo_acesso": data(usuario.last_login),
            "aceitou_politica_de_privacidade_em": data(usuario.termos_aceitos_em),
            "jeito_da_assistente": usuario.get_personalidade_display(),
        },
        "consultas": [
            {
                "clinica": ag.servico.clinica.nome,
                "servico": ag.servico.nome,
                "profissional": ag.horario.profissional.nome,
                "inicio": data(ag.horario.inicio),
                "situacao": ag.status_para_exibir(),
                "recado_para_a_clinica": ag.observacao,
                "mensagem_da_clinica": ag.mensagem_clinica,
                "pedida_em": data(ag.criado_em),
            }
            for ag in Agendamento.objects.filter(paciente=usuario).select_related(
                "servico__clinica", "horario__profissional"
            )
        ],
        "familiares_autorizados": [
            {
                "familiar": a.familiar.nome,
                "parentesco": a.get_parentesco_display(),
                "situacao": a.get_status_display(),
                "pode_marcar": a.pode_agendar,
                "pode_cancelar": a.pode_cancelar,
                "pedida_em": data(a.pedida_em),
                "respondida_em": data(a.respondida_em),
                "encerrada_em": data(a.encerrada_em),
            }
            for a in usuario.autorizacoes_dadas.select_related("familiar")
        ],
        "pessoas_que_acompanho": [
            {
                "paciente": a.paciente.nome,
                "situacao": a.get_status_display(),
                "pedida_em": data(a.pedida_em),
            }
            for a in usuario.autorizacoes_recebidas.select_related("paciente")
        ],
        "avisos": [
            {"texto": n.texto, "criado_em": data(n.criada_em), "lido": n.lida}
            for n in usuario.notificacoes.all()
        ],
    }
    return dados


@login_required
def baixar_dados(request):
    conteudo = json.dumps(_dados_da_pessoa(request.user), ensure_ascii=False, indent=2)
    resposta = HttpResponse(conteudo, content_type="application/json; charset=utf-8")
    resposta["Content-Disposition"] = 'attachment; filename="meus-dados-a-recepcionista.json"'
    return resposta


@login_required
def excluir_conta(request):
    usuario = request.user
    if usuario.eh_clinica or usuario.eh_admin:
        messages.error(
            request,
            "Contas de clínica e de administrador não podem ser apagadas por aqui, porque "
            "isso afetaria as consultas dos pacientes. Fale com o administrador do sistema.",
        )
        return redirect("usuarios:meus_dados")

    if request.method == "POST":
        form = ExcluirContaForm(usuario, request.POST)
        if form.is_valid():
            with transaction.atomic():
                # Avisa as clínicas sobre as consultas futuras, que deixam de existir.
                # Ao apagar a conta, o banco apaga junto as consultas, os avisos e as
                # autorizações dessa pessoa (on_delete=CASCADE), e os horários ficam livres.
                futuras = Agendamento.objects.filter(
                    paciente=usuario, status__in=Agendamento.STATUS_ATIVOS,
                    horario__inicio__gt=timezone.now(),
                ).select_related("servico__clinica__responsavel", "horario")
                for ag in futuras:
                    Notificacao.objects.create(
                        usuario=ag.servico.clinica.responsavel,
                        texto=f"{ag.paciente.nome} apagou a conta. A consulta de {regras.quando(ag.horario)} "
                              f"({ag.servico.nome}) foi cancelada e o horário ficou livre.",
                    )
                logout(request)
                usuario.delete()
            messages.success(request, "Sua conta e seus dados foram apagados. Obrigado por ter usado o A Recepcionista.")
            return redirect("core:home")
    else:
        form = ExcluirContaForm(usuario)
    return render(request, "usuarios/excluir_conta.html", {"form": form})


# ---------------------------------------------------------------------------
# Familiares autorizados
# ---------------------------------------------------------------------------

@somente(Usuario.Tipo.PACIENTE, Usuario.Tipo.FAMILIAR)
def familiares(request):
    """Mesma página, conteúdo diferente: o paciente vê quem pode ajudá-lo;
    o familiar vê quem ele acompanha e pode pedir acesso a alguém."""
    if request.user.eh_paciente:
        autorizacoes = request.user.autorizacoes_dadas.select_related("familiar")
        contexto = {
            "pendentes": [
                (a, PermissoesForm(instance=a, prefix=f"p{a.pk}"))
                for a in autorizacoes if a.status == Autorizacao.Status.PENDENTE
            ],
            "ativas": [(a, PermissoesForm(instance=a, prefix=f"a{a.pk}")) for a in autorizacoes if a.esta_ativa],
            "encerradas": [a for a in autorizacoes if a.status in (Autorizacao.Status.RECUSADA, Autorizacao.Status.REVOGADA)][:10],
        }
        return render(request, "usuarios/familiares_paciente.html", contexto)

    autorizacoes = request.user.autorizacoes_recebidas.select_related("paciente")
    contexto = {
        "form": PedidoAcessoForm(),
        "ativas": [a for a in autorizacoes if a.esta_ativa],
        "pendentes": [a for a in autorizacoes if a.status == Autorizacao.Status.PENDENTE],
        "encerradas": [a for a in autorizacoes if a.status in (Autorizacao.Status.RECUSADA, Autorizacao.Status.REVOGADA)][:10],
    }
    return render(request, "usuarios/familiares_familiar.html", contexto)


@require_POST
@somente(Usuario.Tipo.FAMILIAR)
def pedir_acesso(request):
    form = PedidoAcessoForm(request.POST)
    if not form.is_valid():
        autorizacoes = request.user.autorizacoes_recebidas.select_related("paciente")
        return render(request, "usuarios/familiares_familiar.html", {
            "form": form,
            "ativas": [a for a in autorizacoes if a.esta_ativa],
            "pendentes": [a for a in autorizacoes if a.status == Autorizacao.Status.PENDENTE],
            "encerradas": [],
        })

    email = form.cleaned_data["email_paciente"]
    paciente = Usuario.objects.filter(email__iexact=email, tipo=Usuario.Tipo.PACIENTE, is_active=True).first()
    pendentes = request.user.autorizacoes_recebidas.filter(status=Autorizacao.Status.PENDENTE).count()

    if pendentes >= 5:
        messages.error(request, "Você já tem 5 pedidos esperando resposta. Aguarde a resposta antes de pedir outros.")
    elif paciente is None:
        # Não dizemos se o e-mail existe ou não (protege a privacidade de quem tem conta).
        messages.info(
            request,
            "Não foi possível enviar o pedido para esse e-mail. Confira se é o e-mail que o seu "
            "familiar usa para entrar e se a conta dele é de paciente.",
        )
    elif Autorizacao.objects.filter(
        paciente=paciente, familiar=request.user,
        status__in=[Autorizacao.Status.PENDENTE, Autorizacao.Status.ATIVA],
    ).exists():
        messages.info(request, "Você já tem um pedido ou uma autorização com essa pessoa.")
    else:
        aut = Autorizacao.objects.create(
            paciente=paciente, familiar=request.user, parentesco=form.cleaned_data["parentesco"],
        )
        Notificacao.objects.create(
            usuario=paciente,
            texto=f"{request.user.nome} ({aut.get_parentesco_display().lower()}) pediu para acompanhar "
                  "suas consultas. Você decide se autoriza.",
            link=reverse("usuarios:familiares"),
        )
        messages.success(request, f"Pedido enviado. Agora {paciente.get_short_name()} precisa autorizar.")
    return redirect("usuarios:familiares")


@require_POST
@somente(Usuario.Tipo.PACIENTE)
def responder_pedido(request, pk):
    aut = get_object_or_404(Autorizacao, pk=pk, paciente=request.user, status=Autorizacao.Status.PENDENTE)
    if request.POST.get("decisao") == "autorizar":
        form = PermissoesForm(request.POST, instance=aut, prefix=f"p{aut.pk}")
        if form.is_valid():
            aut = form.save(commit=False)
            aut.status = Autorizacao.Status.ATIVA
            aut.respondida_em = timezone.now()
            aut.save()
            Notificacao.objects.create(
                usuario=aut.familiar,
                texto=f"{request.user.nome} autorizou você a acompanhar as consultas. {aut.permissoes_em_texto()}",
                link=reverse("agendamentos:lista"),
            )
            messages.success(request, f"Pronto. {aut.familiar.get_short_name()} agora pode acompanhar suas consultas.")
    else:
        aut.status = Autorizacao.Status.RECUSADA
        aut.respondida_em = timezone.now()
        aut.save()
        Notificacao.objects.create(
            usuario=aut.familiar, texto=f"{request.user.nome} não autorizou o acompanhamento das consultas.",
        )
        messages.success(request, "Pedido recusado.")
    return redirect("usuarios:familiares")


@require_POST
@somente(Usuario.Tipo.PACIENTE)
def alterar_permissoes(request, pk):
    aut = get_object_or_404(Autorizacao, pk=pk, paciente=request.user, status=Autorizacao.Status.ATIVA)
    form = PermissoesForm(request.POST, instance=aut, prefix=f"a{aut.pk}")
    if form.is_valid():
        aut = form.save()
        Notificacao.objects.create(
            usuario=aut.familiar,
            texto=f"{request.user.nome} mudou o que você pode fazer. {aut.permissoes_em_texto()}",
        )
        messages.success(request, f"Permissões de {aut.familiar.get_short_name()} atualizadas.")
    return redirect("usuarios:familiares")


@require_POST
@somente(Usuario.Tipo.PACIENTE, Usuario.Tipo.FAMILIAR)
def encerrar_autorizacao(request, pk):
    """O paciente retira a autorização, ou o familiar deixa de acompanhar."""
    usuario = request.user
    if usuario.eh_paciente:
        aut = get_object_or_404(Autorizacao, pk=pk, paciente=usuario, status=Autorizacao.Status.ATIVA)
        outra_pessoa, texto = aut.familiar, f"{usuario.nome} retirou a autorização para você acompanhar as consultas."
    else:
        aut = get_object_or_404(
            Autorizacao, pk=pk, familiar=usuario,
            status__in=[Autorizacao.Status.ATIVA, Autorizacao.Status.PENDENTE],
        )
        outra_pessoa, texto = aut.paciente, f"{usuario.nome} deixou de acompanhar suas consultas."
    aut.status = Autorizacao.Status.REVOGADA
    aut.encerrada_em = timezone.now()
    aut.save()
    Notificacao.objects.create(usuario=outra_pessoa, texto=texto)
    messages.success(request, "Autorização encerrada.")
    return redirect("usuarios:familiares")
