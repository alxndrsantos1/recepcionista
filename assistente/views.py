"""
A conversa guiada da assistente virtual.

Como a conversa "lembra" em que passo está sem guardar nada?
Cada passo é um endereço com parâmetros, por exemplo:

    /assistente/?passo=servicos&especialidade=2&clinica=5

Assim o botão "Voltar" do navegador funciona, e nenhuma conversa fica
guardada no banco. Os dados mostrados (especialidades, clínicas, serviços
e horários) são lidos das tabelas reais a cada passo.

Quando a pessoa escreve uma frase, ela é enviada por POST (o texto não
aparece no endereço nem nos registros do servidor), interpretada em
assistente/conversa.py e descartada.
"""
from urllib.parse import urlencode

from django.contrib import messages
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from agendamentos import regras
from agendamentos.forms import PedidoForm
from agendamentos.models import Agendamento
from clinicas.models import Clinica, Especialidade, Horario, Servico
from core.views import saudacao_do_momento

from . import conversa as c

PASSOS_DO_PEDIDO = 5  # tipo de atendimento → clínica → serviço → horário → confirmar


def _url(passo, **params):
    params = {k: v for k, v in params.items() if v not in (None, "")}
    return f"{reverse('assistente:conversa')}?{urlencode({'passo': passo, **params})}"


def _personalidade(request):
    if request.user.is_authenticated:
        return request.user.personalidade
    return request.session.get("personalidade", c.PADRAO)


def _int(valor):
    try:
        return int(valor)
    except (TypeError, ValueError):
        return None


def _especialidades_disponiveis():
    """Só mostramos tipos de atendimento que tenham pelo menos um serviço ativo
    numa clínica aprovada (assim nenhum botão leva a uma lista vazia)."""
    return Especialidade.objects.filter(servicos__ativo=True, servicos__clinica__aprovada=True).distinct()


def _opcao(titulo, url, detalhe="", icone="seta"):
    return {"titulo": titulo, "url": url, "detalhe": detalhe, "icone": icone}


OPCOES_INICIO = [
    ("Quero marcar uma consulta", "marcar", "Escolha o atendimento, a clínica e o horário.", "calendario"),
    ("Quero ver minhas consultas", "minhas", "Veja se já foram confirmadas.", "lista"),
    ("Quero cancelar ou trocar uma consulta", "cancelar", "Mostro tudo antes de cancelar.", "cancelar"),
    ("Tenho uma dúvida", "duvidas", "Pagamento, familiares, privacidade…", "duvida"),
    ("É uma emergência", "emergencia", "Telefones de socorro.", "alerta"),
]


def _opcoes_inicio():
    return [_opcao(t, _url(p), d, i) for t, p, d, i in OPCOES_INICIO]


# ---------------------------------------------------------------------------
# Cada passo da conversa é uma função que devolve o que mostrar.
# ---------------------------------------------------------------------------

def passo_inicio(request, jeito):
    nome = f", {request.user.get_short_name()}" if request.user.is_authenticated else ""
    return {
        "falas": [
            c.falar("ola", jeito, saudacao=saudacao_do_momento(), nome=nome),
            c.falar("o_que_fazer", jeito),
        ],
        "opcoes": _opcoes_inicio(),
        "mostrar_texto_livre": True,
    }


def passo_marcar(request, jeito):
    if request.user.is_authenticated and not request.user.pode_marcar_consultas:
        return {"falas": [c.falar("sem_permissao_marcar", jeito)], "opcoes": [_opcao("Ir para o meu painel", reverse("core:painel"))]}
    especialidades = _especialidades_disponiveis()
    if not especialidades:
        return {"falas": ["Ainda não há clínicas com atendimentos cadastrados. Volte mais tarde, por favor."],
                "opcoes": [_opcao("Voltar ao início", _url("inicio"))]}
    return {
        "eco": "Quero marcar uma consulta.",
        "falas": [c.falar("escolher_especialidade", jeito), c.falar("nao_sei_especialidade", jeito)],
        "opcoes": [_opcao(e.nome, _url("clinicas", especialidade=e.pk), e.descricao) for e in especialidades],
        "progresso": 1,
        "voltar": _url("inicio"),
    }


def passo_clinicas(request, jeito):
    especialidade = Especialidade.objects.filter(pk=_int(request.GET.get("especialidade"))).first()
    if especialidade is None:
        return passo_marcar(request, jeito)
    clinicas = (
        Clinica.objects.visiveis()
        .filter(servicos__especialidade=especialidade, servicos__ativo=True)
        .distinct()
        .order_by("nome")
    )
    opcoes = []
    for clinica in clinicas:
        modalidades = set(
            clinica.servicos.filter(especialidade=especialidade, ativo=True).values_list("modalidade", flat=True)
        )
        detalhe = f"{clinica.bairro}, {clinica.cidade}/{clinica.uf}"
        if modalidades == {"online"}:
            detalhe += " · só online"
        elif "online" in modalidades:
            detalhe += " · presencial ou online"
        if clinica.demonstracao:
            detalhe += " · clínica fictícia de demonstração"
        opcoes.append(_opcao(clinica.nome, _url("servicos", especialidade=especialidade.pk, clinica=clinica.pk), detalhe, "clinica"))
    return {
        "eco": especialidade.nome,
        "falas": [c.falar(
            "escolher_clinica", jeito, especialidade=especialidade.nome,
            lugares="1 lugar" if len(opcoes) == 1 else f"{len(opcoes)} lugares",
        )],
        "opcoes": opcoes,
        "progresso": 2,
        "voltar": _url("marcar"),
    }


def passo_servicos(request, jeito):
    especialidade = Especialidade.objects.filter(pk=_int(request.GET.get("especialidade"))).first()
    clinica = Clinica.objects.visiveis().filter(pk=_int(request.GET.get("clinica"))).first()
    if especialidade is None or clinica is None:
        return passo_marcar(request, jeito)
    servicos = clinica.servicos.filter(especialidade=especialidade, ativo=True)
    opcoes = []
    for servico in servicos:
        partes = [servico.duracao_em_texto(), servico.get_modalidade_display()]
        partes.append(f"R$ {servico.preco:.2f}".replace(".", ",") if servico.preco is not None else "valor informado pela clínica")
        opcoes.append(_opcao(servico.nome, _url("horario", servico=servico.pk), " · ".join(partes)))
    return {
        "eco": clinica.nome,
        "falas": [c.falar("escolher_servico", jeito, clinica=clinica.nome, especialidade=especialidade.nome)],
        "opcoes": opcoes,
        "progresso": 3,
        "voltar": _url("clinicas", especialidade=especialidade.pk),
        "clinica": clinica,
    }


def passo_horario(request, jeito):
    servico = Servico.objects.filter(pk=_int(request.GET.get("servico")), ativo=True, clinica__aprovada=True).select_related("clinica", "especialidade").first()
    if servico is None:
        return passo_marcar(request, jeito)
    livres = regras.sem_conflito_com(regras.horarios_livres(servico)[:30], request.user)[:24]
    voltar = _url("servicos", especialidade=servico.especialidade_id, clinica=servico.clinica_id)
    if not livres:
        return {
            "eco": servico.nome,
            "falas": [c.falar("sem_horarios", jeito)],
            "opcoes": [
                _opcao("Ver outras clínicas", _url("clinicas", especialidade=servico.especialidade_id)),
                _opcao("Voltar ao início", _url("inicio")),
            ],
            "progresso": 4,
            "voltar": voltar,
        }
    for h in livres:
        h.url_assistente = _url("confirmar", servico=servico.pk, horario=h.pk)
    return {
        "eco": servico.nome,
        "falas": [c.falar("escolher_horario", jeito)],
        "dias": regras.agrupar_por_dia(livres),
        "progresso": 4,
        "voltar": voltar,
        "servico": servico,
        "mais_horarios": reverse("agendamentos:escolher_horario", args=[servico.pk]),
    }


def passo_confirmar(request, jeito):
    servico = Servico.objects.filter(pk=_int(request.GET.get("servico")), ativo=True, clinica__aprovada=True).select_related("clinica").first()
    horario = Horario.objects.filter(pk=_int(request.GET.get("horario"))).select_related("profissional").first()
    if servico is None or horario is None:
        return passo_marcar(request, jeito)
    voltar = _url("horario", servico=servico.pk)
    try:
        regras.validar_servico_e_horario(servico, horario)
        if horario.agendamento_ativo():
            raise regras.RegraDeAgendamento("Que pena: alguém acabou de reservar este horário. Escolha outro, por favor.")
    except regras.RegraDeAgendamento as erro:
        return {"falas": [str(erro)], "opcoes": [_opcao("Escolher outro horário", voltar)], "progresso": 4, "voltar": voltar}

    contexto = {
        "eco": regras.quando(horario).capitalize(),
        "falas": [c.falar("confirmar", jeito)],
        "progresso": 5,
        "voltar": voltar,
        "resumo": {"servico": servico, "horario": horario},
        "url_pedido": reverse("agendamentos:confirmar", args=[servico.pk, horario.pk]),
    }
    usuario = request.user
    if not usuario.is_authenticated:
        proximo = request.get_full_path()
        contexto["falas"].append(c.falar("precisa_entrar", jeito))
        contexto["opcoes"] = [
            _opcao("Entrar na minha conta", f"{reverse('usuarios:entrar')}?{urlencode({'next': proximo})}"),
            _opcao("Criar uma conta", f"{reverse('usuarios:cadastro')}?{urlencode({'next': proximo})}"),
        ]
    elif not usuario.pode_marcar_consultas:
        contexto["falas"] = [c.falar("sem_permissao_marcar", jeito)]
    else:
        pacientes = regras.pacientes_que_posso_agendar(usuario)
        if not pacientes.exists():
            contexto["falas"].append(
                "Para marcar por outra pessoa, ela precisa autorizar você primeiro. Peça acesso na página Familiares."
            )
            contexto["opcoes"] = [_opcao("Ir para Familiares", reverse("usuarios:familiares"))]
        else:
            contexto["form"] = PedidoForm(pacientes=pacientes, usuario=usuario)
    return contexto


def passo_pronto(request, jeito):
    agendamento = None
    if request.user.is_authenticated:
        agendamento = regras.agendamentos_visiveis(request.user).filter(pk=_int(request.GET.get("agendamento"))).first()
    if agendamento is None:
        return passo_inicio(request, jeito)
    return {
        "falas": [c.falar("pronto", jeito)],
        "agendamento_pronto": agendamento,
        "opcoes": [
            _opcao("Ver esta consulta", reverse("agendamentos:detalhe", args=[agendamento.pk]), icone="lista"),
            _opcao("Marcar outra consulta", _url("marcar"), icone="calendario"),
            _opcao("Ir para o meu painel", reverse("core:painel")),
        ],
    }


def _consultas_futuras(usuario):
    return (
        regras.agendamentos_visiveis(usuario)
        .filter(horario__inicio__gt=timezone.now(), status__in=Agendamento.STATUS_ATIVOS)
        .order_by("horario__inicio")
    )


def _precisa_login(jeito, request):
    proximo = request.get_full_path()
    return {
        "falas": ["Para isso, entre na sua conta primeiro."],
        "opcoes": [
            _opcao("Entrar na minha conta", f"{reverse('usuarios:entrar')}?{urlencode({'next': proximo})}"),
            _opcao("Criar uma conta", f"{reverse('usuarios:cadastro')}?{urlencode({'next': proximo})}"),
        ],
        "voltar": _url("inicio"),
    }


def passo_minhas(request, jeito):
    if not request.user.is_authenticated:
        return _precisa_login(jeito, request)
    consultas = list(_consultas_futuras(request.user)[:6])
    if not consultas:
        return {"eco": "Quero ver minhas consultas.", "falas": [c.falar("minhas_vazio", jeito)],
                "opcoes": [_opcao("Quero marcar uma consulta", _url("marcar"), icone="calendario")], "voltar": _url("inicio")}
    return {
        "eco": "Quero ver minhas consultas.",
        "falas": [c.falar("minhas", jeito)],
        "consultas": consultas,
        "opcoes": [
            _opcao("Ver todas as consultas", reverse("agendamentos:lista"), icone="lista"),
            _opcao("Marcar outra consulta", _url("marcar"), icone="calendario"),
        ],
        "voltar": _url("inicio"),
    }


def passo_cancelar(request, jeito):
    if not request.user.is_authenticated:
        return _precisa_login(jeito, request)
    cancelaveis = [ag for ag in _consultas_futuras(request.user)[:10] if "cancelar" in regras.acoes_permitidas(request.user, ag)]
    if not cancelaveis:
        return {"eco": "Quero cancelar uma consulta.", "falas": [c.falar("cancelar_vazio", jeito)],
                "opcoes": [_opcao("Ver minhas consultas", reverse("agendamentos:lista"), icone="lista")], "voltar": _url("inicio")}
    opcoes = [
        _opcao(f"{ag.servico.nome} — {regras.quando(ag.horario)}",
               reverse("agendamentos:detalhe", args=[ag.pk]),
               f"{ag.servico.clinica.nome}" + ("" if ag.paciente == request.user else f" · para {ag.paciente.nome}"),
               "cancelar")
        for ag in cancelaveis
    ]
    return {
        "eco": "Quero cancelar ou trocar uma consulta.",
        "falas": [c.falar("cancelar", jeito), "Ao abrir a consulta, você escolhe entre “Cancelar” e “Trocar o horário”."],
        "opcoes": opcoes,
        "voltar": _url("inicio"),
    }


def passo_duvidas(request, jeito):
    return {
        "eco": "Tenho uma dúvida.",
        "falas": [c.falar("duvidas", jeito)],
        "opcoes": [_opcao(pergunta, _url("duvida", id=chave), icone="duvida") for chave, pergunta, _ in c.DUVIDAS],
        "voltar": _url("inicio"),
    }


def passo_duvida(request, jeito):
    item = c.buscar_duvida(request.GET.get("id", ""))
    if item is None:
        return passo_duvidas(request, jeito)
    _, pergunta, resposta = item
    return {
        "eco": pergunta,
        "falas": [resposta],
        "opcoes": [_opcao("Outra dúvida", _url("duvidas"), icone="duvida"), _opcao("Voltar ao início", _url("inicio"))],
        "voltar": _url("duvidas"),
    }


def passo_emergencia(request, jeito, sofrimento=False):
    # Em emergência a assistente fala sempre do mesmo jeito: claro e direto.
    falas = [
        "Se for uma emergência, não espere: ligue agora para o SAMU, no 192. A ligação é gratuita.",
        "Em caso de incêndio, acidente ou resgate, ligue para os Bombeiros, no 193.",
    ]
    if sofrimento:
        falas = [
            "Sinto muito que você esteja passando por isso. Você não está sozinho(a).",
            "Ligue para o CVV, no 188. A ligação é gratuita, sigilosa e funciona 24 horas. Também dá para conversar pelo site cvv.org.br.",
            "Se houver risco imediato, ligue para o SAMU, no 192.",
        ]
    return {
        "falas": falas,
        "emergencia": True,
        "sofrimento": sofrimento,
        "opcoes": [_opcao("Não é emergência: quero marcar uma consulta", _url("marcar"), icone="calendario"),
                   _opcao("Voltar ao início", _url("inicio"))],
    }


def passo_sintomas(request, jeito):
    return {
        "falas": [c.falar("sintomas", jeito),
                  "Se os sintomas forem fortes ou começaram de repente, procure atendimento: SAMU 192."],
        "opcoes": [_opcao("Quero marcar uma consulta", _url("marcar"), icone="calendario"),
                   _opcao("É uma emergência", _url("emergencia"), icone="alerta")],
        "voltar": _url("inicio"),
    }


PASSOS = {
    "inicio": passo_inicio,
    "marcar": passo_marcar,
    "clinicas": passo_clinicas,
    "servicos": passo_servicos,
    "horario": passo_horario,
    "confirmar": passo_confirmar,
    "pronto": passo_pronto,
    "minhas": passo_minhas,
    "cancelar": passo_cancelar,
    "duvidas": passo_duvidas,
    "duvida": passo_duvida,
    "emergencia": passo_emergencia,
    "sintomas": passo_sintomas,
}


def _renderizar(request, passo, contexto):
    jeito = _personalidade(request)
    contexto.setdefault("opcoes", [])
    contexto.update({
        "passo": passo,
        "jeito": jeito,
        "personalidades": [(p, p.capitalize().replace("Descontraida", "Descontraída")) for p in c.PERSONALIDADES],
        "total_passos": PASSOS_DO_PEDIDO,
    })
    return render(request, "assistente/conversa.html", contexto)


def conversa(request):
    passo = request.GET.get("passo", "inicio")
    funcao = PASSOS.get(passo, passo_inicio)
    if funcao is passo_inicio:
        passo = "inicio"
    return _renderizar(request, passo, funcao(request, _personalidade(request)))


@require_POST
def escrever(request):
    """Recebe a frase digitada, descobre a intenção e leva ao passo certo.
    A frase NÃO é guardada: depois desta função, ela deixa de existir."""
    texto = request.POST.get("texto", "")[:300]
    jeito = _personalidade(request)
    intencao, especialidade = c.entender(texto, list(_especialidades_disponiveis()))

    if intencao == "sofrimento":
        return _renderizar(request, "emergencia", passo_emergencia(request, jeito, sofrimento=True))
    if intencao == "emergencia":
        return _renderizar(request, "emergencia", passo_emergencia(request, jeito))
    if intencao == "sintomas":
        return _renderizar(request, "sintomas", passo_sintomas(request, jeito))
    if intencao == "especialidade":
        if c.menciona_sintoma(texto):
            messages.info(request, c.falar("sintomas", jeito))
        return redirect(_url("clinicas", especialidade=especialidade.pk))
    if intencao in ("cancelar", "remarcar"):
        return redirect(_url("cancelar"))
    if intencao in ("minhas", "marcar", "duvidas"):
        return redirect(_url(intencao))
    if intencao == "ola":
        return redirect(_url("inicio"))

    contexto = passo_inicio(request, jeito)
    contexto["falas"] = [c.falar("nao_entendi", jeito)]
    return _renderizar(request, "inicio", contexto)


@require_POST
def mudar_jeito(request):
    jeito = request.POST.get("jeito")
    if jeito in c.PERSONALIDADES:
        request.session["personalidade"] = jeito
        if request.user.is_authenticated:
            request.user.personalidade = jeito
            request.user.save(update_fields=["personalidade"])
    voltar = request.POST.get("voltar", "")
    if voltar.startswith(reverse("assistente:conversa")):
        return redirect(voltar)
    return redirect("assistente:conversa")
