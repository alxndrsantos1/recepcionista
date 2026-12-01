"""
Regras de negócio dos agendamentos.

Este é o arquivo mais importante do sistema. TODA mudança em um agendamento
passa por uma função daqui: solicitar, confirmar, recusar, cancelar,
concluir e remarcar. As views (páginas) e a assistente virtual só chamam
estas funções; elas nunca mudam um agendamento "na mão".

Vantagens de concentrar as regras aqui:
- a regra é escrita uma vez só e vale para todas as telas;
- fica fácil testar (veja agendamentos/tests.py);
- fica fácil explicar na apresentação.

Quando uma regra é quebrada, levantamos RegraDeAgendamento com uma mensagem
em português simples, que a página mostra para a pessoa.
"""
from datetime import timedelta
from itertools import groupby

from django.db import IntegrityError, transaction
from django.db.models import DurationField, Exists, ExpressionWrapper, F, OuterRef
from django.urls import reverse
from django.utils import formats, timezone

from clinicas.models import Horario
from usuarios.models import Autorizacao, Usuario

from .models import Agendamento, HistoricoAgendamento, Notificacao

# Um horário só pode ser pedido se começar daqui a pelo menos 30 minutos.
ANTECEDENCIA_MINIMA = timedelta(minutes=30)
# Para evitar abuso, cada paciente pode ter no máximo 10 consultas futuras ativas.
LIMITE_CONSULTAS_ATIVAS = 10

S = Agendamento.Status


class RegraDeAgendamento(Exception):
    """Uma regra foi quebrada. A mensagem é mostrada para a pessoa."""


# ---------------------------------------------------------------------------
# Textos de apoio
# ---------------------------------------------------------------------------

def quando(horario):
    """Ex.: "segunda-feira, 30/11 às 09:00"."""
    local = timezone.localtime(horario.inicio)
    return f"{formats.date_format(local, 'l, d/m')} às {local:%H:%M}"


# ---------------------------------------------------------------------------
# Horários livres
# ---------------------------------------------------------------------------

def horarios_livres(servico, profissional=None):
    """Horários que um paciente pode escolher para este serviço.

    Um horário aparece se:
    - é de um profissional ativo que faz este serviço, na mesma clínica;
    - não está bloqueado e começa daqui a pelo menos 30 minutos;
    - dura pelo menos o tempo do serviço;
    - não tem nenhum agendamento ativo (solicitado ou confirmado).
    """
    profissionais = servico.profissionais.filter(ativo=True, clinica=servico.clinica)
    if profissional is not None:
        profissionais = profissionais.filter(pk=profissional.pk)
    ocupado = Agendamento.objects.filter(horario=OuterRef("pk"), status__in=Agendamento.STATUS_ATIVOS)
    return (
        Horario.objects.filter(
            profissional__in=profissionais,
            bloqueado=False,
            inicio__gte=timezone.now() + ANTECEDENCIA_MINIMA,
        )
        .annotate(tempo=ExpressionWrapper(F("fim") - F("inicio"), output_field=DurationField()))
        .filter(tempo__gte=timedelta(minutes=servico.duracao_minutos))
        .exclude(Exists(ocupado))
        .select_related("profissional")
        .order_by("inicio", "profissional__nome")
    )


def sem_conflito_com(horarios, paciente):
    """Tira da lista os horários que batem com consultas que o paciente já tem.
    Assim a pessoa nem vê um horário que seria recusado."""
    if paciente is None or not getattr(paciente, "is_authenticated", False) or not paciente.eh_paciente:
        return list(horarios)
    ocupados = list(
        Agendamento.objects.filter(
            paciente=paciente, status__in=Agendamento.STATUS_ATIVOS, horario__fim__gt=timezone.now(),
        ).values_list("horario__inicio", "horario__fim")
    )
    return [h for h in horarios if not any(i < h.fim and f > h.inicio for i, f in ocupados)]


def agrupar_por_dia(horarios):
    """Transforma uma lista de horários em [(data, [horários daquele dia]), ...]."""
    def dia(h):
        return timezone.localtime(h.inicio).date()

    return [(data, list(grupo)) for data, grupo in groupby(horarios, key=dia)]


# ---------------------------------------------------------------------------
# Quem pode ver e fazer o quê
# ---------------------------------------------------------------------------

def autorizacao_ativa(familiar, paciente):
    if not familiar.is_authenticated or not familiar.eh_familiar:
        return None
    return Autorizacao.objects.filter(
        familiar=familiar, paciente=paciente, status=Autorizacao.Status.ATIVA,
    ).first()


def pacientes_acompanhados(familiar):
    """Pacientes que autorizaram este familiar (qualquer permissão)."""
    return Usuario.objects.filter(
        autorizacoes_dadas__familiar=familiar,
        autorizacoes_dadas__status=Autorizacao.Status.ATIVA,
    ).distinct()


def pacientes_que_posso_agendar(usuario):
    """Para quem esta pessoa pode marcar consultas."""
    if usuario.eh_paciente:
        return Usuario.objects.filter(pk=usuario.pk)
    if usuario.eh_familiar:
        return Usuario.objects.filter(
            autorizacoes_dadas__familiar=usuario,
            autorizacoes_dadas__status=Autorizacao.Status.ATIVA,
            autorizacoes_dadas__pode_agendar=True,
        ).distinct()
    return Usuario.objects.none()


def agendamentos_visiveis(usuario):
    """Os agendamentos que esta pessoa pode ver nas páginas do site."""
    base = Agendamento.objects.select_related(
        "paciente", "servico", "servico__clinica", "servico__especialidade",
        "horario", "horario__profissional",
    )
    if usuario.eh_paciente:
        return base.filter(paciente=usuario)
    if usuario.eh_familiar:
        return base.filter(paciente__in=pacientes_acompanhados(usuario))
    if usuario.eh_clinica:
        return base.filter(servico__clinica__responsavel=usuario)
    return base.none()


def papel_no_agendamento(usuario, agendamento):
    """Devolve "paciente", "familiar", "clinica" ou None (não pode ver)."""
    if not usuario.is_authenticated:
        return None
    if usuario.pk == agendamento.paciente_id:
        return "paciente"
    if usuario.eh_clinica and agendamento.servico.clinica.responsavel_id == usuario.pk:
        return "clinica"
    if autorizacao_ativa(usuario, agendamento.paciente):
        return "familiar"
    return None


def acoes_permitidas(usuario, agendamento):
    """Conjunto de ações que esta pessoa pode fazer AGORA neste agendamento."""
    papel = papel_no_agendamento(usuario, agendamento)
    acoes = set()
    futuro = not agendamento.ja_passou

    if papel == "clinica":
        if agendamento.status == S.SOLICITADO and futuro:
            acoes.update({"confirmar", "recusar"})
        if agendamento.esta_ativo and futuro:
            acoes.add("cancelar")
        if agendamento.status == S.CONFIRMADO and not futuro:
            acoes.add("concluir")
    elif papel in ("paciente", "familiar"):
        if papel == "paciente":
            pode_cancelar = pode_agendar = True
        else:
            aut = autorizacao_ativa(usuario, agendamento.paciente)
            pode_cancelar, pode_agendar = aut.pode_cancelar, aut.pode_agendar
        if agendamento.esta_ativo and futuro:
            if pode_cancelar:
                acoes.add("cancelar")
                if pode_agendar:
                    acoes.add("remarcar")  # remarcar = cancelar o antigo + pedir um novo
    return acoes


MENSAGEM_SEM_PERMISSAO = {
    "confirmar": "Este pedido não pode mais ser confirmado.",
    "recusar": "Este pedido não pode mais ser recusado.",
    "cancelar": "Esta consulta não pode ser cancelada agora.",
    "concluir": "Só dá para registrar como realizada uma consulta confirmada cujo horário já chegou.",
    "remarcar": "Esta consulta não pode ser remarcada agora.",
}


def exigir(usuario, agendamento, acao):
    if acao not in acoes_permitidas(usuario, agendamento):
        raise RegraDeAgendamento(MENSAGEM_SEM_PERMISSAO[acao])


# ---------------------------------------------------------------------------
# Histórico e avisos
# ---------------------------------------------------------------------------

def _registrar(agendamento, anterior, novo, autor, observacao=""):
    HistoricoAgendamento.objects.create(
        agendamento=agendamento,
        status_anterior=anterior,
        status_novo=novo,
        autor=autor if autor and autor.is_authenticated else None,
        observacao=observacao[:300],
    )


def _avisar(agendamento, autor, *, lado_paciente="", lado_clinica=""):
    """Cria avisos para quem se interessa por esta consulta, menos para quem fez a ação.

    Em lado_paciente, "{sujeito}" vira "Sua consulta" para o paciente e
    "A consulta de Maria" para os familiares autorizados.
    """
    link = reverse("agendamentos:detalhe", args=[agendamento.pk])
    paciente = agendamento.paciente
    avisos = []
    if lado_paciente:
        if paciente != autor:
            avisos.append(Notificacao(
                usuario=paciente, agendamento=agendamento, link=link,
                texto=lado_paciente.format(sujeito="Sua consulta")[:300],
            ))
        familiares = Usuario.objects.filter(
            autorizacoes_recebidas__paciente=paciente,
            autorizacoes_recebidas__status=Autorizacao.Status.ATIVA,
        ).distinct()
        for familiar in familiares:
            if familiar != autor:
                avisos.append(Notificacao(
                    usuario=familiar, agendamento=agendamento, link=link,
                    texto=lado_paciente.format(sujeito=f"A consulta de {paciente.get_short_name()}")[:300],
                ))
    responsavel = agendamento.servico.clinica.responsavel
    if lado_clinica and responsavel != autor:
        avisos.append(Notificacao(usuario=responsavel, agendamento=agendamento, link=link, texto=lado_clinica[:300]))
    Notificacao.objects.bulk_create(avisos)


def _resumo(agendamento):
    return f"{agendamento.servico.nome} ({quando(agendamento.horario)})"


# ---------------------------------------------------------------------------
# Ações
# ---------------------------------------------------------------------------

def validar_servico_e_horario(servico, horario):
    if not servico.ativo or not servico.clinica.aprovada:
        raise RegraDeAgendamento("Este serviço não está disponível no momento.")
    profissional = horario.profissional
    if profissional.clinica_id != servico.clinica_id or not servico.profissionais.filter(
        pk=profissional.pk, ativo=True
    ).exists():
        raise RegraDeAgendamento("Este horário não pertence a este serviço. Escolha outro, por favor.")
    if horario.bloqueado:
        raise RegraDeAgendamento("A clínica fechou este horário. Escolha outro, por favor.")
    if horario.inicio < timezone.now() + ANTECEDENCIA_MINIMA:
        raise RegraDeAgendamento("Este horário já passou ou está perto demais de começar. Escolha outro, por favor.")
    if horario.duracao < timedelta(minutes=servico.duracao_minutos):
        raise RegraDeAgendamento("Este horário é mais curto do que o serviço. Escolha outro, por favor.")


def _conferir_agenda_do_paciente(paciente, horario):
    ocupado = Agendamento.objects.filter(
        paciente=paciente, status__in=Agendamento.STATUS_ATIVOS,
        horario__inicio__lt=horario.fim, horario__fim__gt=horario.inicio,
    )
    if ocupado.exists():
        raise RegraDeAgendamento(
            f"{paciente.get_short_name()} já tem uma consulta nesse mesmo horário. Escolha outro, por favor."
        )
    futuras = Agendamento.objects.filter(
        paciente=paciente, status__in=Agendamento.STATUS_ATIVOS, horario__inicio__gt=timezone.now(),
    ).count()
    if futuras >= LIMITE_CONSULTAS_ATIVAS:
        raise RegraDeAgendamento(
            f"Já existem {LIMITE_CONSULTAS_ATIVAS} consultas marcadas. Cancele alguma antes de pedir outra."
        )


def _criar_reserva(**campos):
    """Cria o agendamento. Se o banco recusar porque o horário foi ocupado
    nesse meio-tempo, devolvemos uma mensagem amigável."""
    if Agendamento.objects.filter(horario=campos["horario"], status__in=Agendamento.STATUS_ATIVOS).exists():
        raise RegraDeAgendamento("Que pena: alguém acabou de reservar este horário. Escolha outro, por favor.")
    try:
        with transaction.atomic():
            return Agendamento.objects.create(**campos)
    except IntegrityError:
        raise RegraDeAgendamento("Que pena: alguém acabou de reservar este horário. Escolha outro, por favor.")


def solicitar(*, usuario, paciente, servico, horario, observacao=""):
    """Paciente (ou familiar autorizado) pede uma consulta. Começa como "solicitado"."""
    if not usuario.pode_marcar_consultas:
        raise RegraDeAgendamento("Contas de clínica e de administrador não marcam consultas.")
    if not paciente.eh_paciente:
        raise RegraDeAgendamento("A consulta precisa ser para uma conta de paciente.")
    if paciente != usuario:
        aut = autorizacao_ativa(usuario, paciente)
        if not aut or not aut.pode_agendar:
            raise RegraDeAgendamento("Você não tem autorização para marcar consultas para esta pessoa.")

    validar_servico_e_horario(servico, horario)

    with transaction.atomic():
        _conferir_agenda_do_paciente(paciente, horario)
        agendamento = _criar_reserva(
            paciente=paciente, horario=horario, servico=servico,
            criado_por=usuario, observacao=(observacao or "").strip()[:300],
        )
        _registrar(agendamento, "", S.SOLICITADO, usuario, "Pedido feito pela plataforma.")
        _avisar(
            agendamento, usuario,
            lado_paciente=(
                "{sujeito} de " + _resumo(agendamento)
                + f" foi pedida por {usuario.nome}. Agora falta a clínica confirmar."
            ),
            lado_clinica=f"Novo pedido de {paciente.nome}: {_resumo(agendamento)}.",
        )
    return agendamento


def _mudar_status(agendamento, novo, autor, *, observacao="", mensagem_clinica=None):
    anterior = agendamento.status
    agendamento.status = novo
    campos = ["status", "atualizado_em"]
    if mensagem_clinica is not None:
        agendamento.mensagem_clinica = mensagem_clinica.strip()[:300]
        campos.append("mensagem_clinica")
    agendamento.save(update_fields=campos)
    _registrar(agendamento, anterior, novo, autor, observacao)


def confirmar(usuario, agendamento, mensagem=""):
    exigir(usuario, agendamento, "confirmar")
    with transaction.atomic():
        _mudar_status(agendamento, S.CONFIRMADO, usuario, observacao=mensagem, mensagem_clinica=mensagem)
        extra = f' Mensagem da clínica: "{mensagem.strip()}"' if mensagem.strip() else ""
        _avisar(
            agendamento, usuario,
            lado_paciente="{sujeito} de " + _resumo(agendamento) + f" foi confirmada pela {agendamento.clinica.nome}." + extra,
        )
    return agendamento


def recusar(usuario, agendamento, mensagem=""):
    exigir(usuario, agendamento, "recusar")
    with transaction.atomic():
        _mudar_status(agendamento, S.RECUSADO, usuario, observacao=mensagem, mensagem_clinica=mensagem)
        extra = f' Mensagem da clínica: "{mensagem.strip()}"' if mensagem.strip() else ""
        _avisar(
            agendamento, usuario,
            lado_paciente="{sujeito} de " + _resumo(agendamento)
            + " não pôde ser aceita pela clínica. Você pode escolher outro horário." + extra,
        )
    return agendamento


def cancelar(usuario, agendamento, motivo=""):
    exigir(usuario, agendamento, "cancelar")
    papel = papel_no_agendamento(usuario, agendamento)
    with transaction.atomic():
        mensagem_clinica = motivo if papel == "clinica" else None
        _mudar_status(agendamento, S.CANCELADO, usuario, observacao=motivo, mensagem_clinica=mensagem_clinica)
        if papel == "clinica":
            extra = f' Motivo: "{motivo.strip()}"' if motivo.strip() else ""
            _avisar(agendamento, usuario, lado_paciente="{sujeito} de " + _resumo(agendamento) + " foi cancelada pela clínica." + extra)
        else:
            _avisar(
                agendamento, usuario,
                lado_paciente="{sujeito} de " + _resumo(agendamento) + f" foi cancelada por {usuario.nome}.",
                lado_clinica=f"{agendamento.paciente.nome} cancelou: {_resumo(agendamento)}. O horário ficou livre de novo.",
            )
    return agendamento


def concluir(usuario, agendamento):
    exigir(usuario, agendamento, "concluir")
    with transaction.atomic():
        _mudar_status(agendamento, S.CONCLUIDO, usuario, observacao="Atendimento realizado.")
    return agendamento


def remarcar(usuario, agendamento, novo_horario):
    """Troca o horário: o agendamento antigo vira "remarcado" e nasce um novo pedido."""
    exigir(usuario, agendamento, "remarcar")
    if novo_horario.pk == agendamento.horario_id:
        raise RegraDeAgendamento("Escolha um horário diferente do atual.")
    validar_servico_e_horario(agendamento.servico, novo_horario)

    with transaction.atomic():
        _mudar_status(agendamento, S.REMARCADO, usuario, observacao=f"Remarcada para {quando(novo_horario)}.")
        _conferir_agenda_do_paciente(agendamento.paciente, novo_horario)
        novo = _criar_reserva(
            paciente=agendamento.paciente, horario=novo_horario, servico=agendamento.servico,
            criado_por=usuario, observacao=agendamento.observacao, remarcado_de=agendamento,
        )
        _registrar(novo, "", S.SOLICITADO, usuario, f"Remarcação da consulta de {quando(agendamento.horario)}.")
        _avisar(
            novo, usuario,
            lado_paciente="{sujeito} foi remarcada por " + usuario.nome
            + f": de {quando(agendamento.horario)} para {quando(novo_horario)}. Agora falta a clínica confirmar.",
            lado_clinica=(
                f"{agendamento.paciente.nome} pediu para remarcar {agendamento.servico.nome}: "
                f"de {quando(agendamento.horario)} para {quando(novo_horario)}."
            ),
        )
    return novo
