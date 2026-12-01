"""
O "cérebro" da assistente virtual guiada.

IMPORTANTE (e vale dizer isso na apresentação): a assistente NÃO é uma
inteligência artificial generativa e não usa nenhuma API paga. Ela funciona
com REGRAS escritas por nós:

1. Na maior parte do tempo, a pessoa só toca em botões (conversa guiada).
2. Se a pessoa escrever, procuramos PALAVRAS-CHAVE no texto
   (ex.: "dentista" → Odontologia; "cancelar" → cancelar uma consulta).
3. Antes de tudo, procuramos sinais de EMERGÊNCIA. Se houver, a assistente
   orienta ligar para o SAMU (192) ou para o CVV (188) e não tenta marcar nada.
4. A assistente nunca diagnostica, nunca indica remédio e nunca substitui
   um profissional de saúde.
5. O texto digitado NÃO é guardado em lugar nenhum: é lido, interpretado e
   descartado na mesma hora.

Os quatro "jeitos" (personalidades) mudam só as palavras. As informações e
os botões são sempre os mesmos, vindos do banco de dados.
"""
import re
import unicodedata

PERSONALIDADES = ("acolhedora", "objetiva", "descontraida", "formal")
PADRAO = "acolhedora"

# ---------------------------------------------------------------------------
# O que a assistente fala, em cada jeito.
# {nome}, {clinica}, {especialidade}, {quantidade} são trocados pelos dados reais.
# ---------------------------------------------------------------------------

FALAS = {
    "ola": {
        "acolhedora": "{saudacao}{nome}! Que bom ter você aqui. Eu ajudo você com calma, um passo de cada vez.",
        "objetiva": "{saudacao}{nome}. Sou a assistente do A Recepcionista.",
        "descontraida": "{saudacao}{nome}! Bora resolver isso juntos? É rapidinho.",
        "formal": "{saudacao}{nome}. Seja bem-vindo(a) ao A Recepcionista. Estou à sua disposição.",
    },
    "o_que_fazer": {
        "acolhedora": "O que você quer fazer hoje?",
        "objetiva": "Escolha uma opção.",
        "descontraida": "O que vai ser hoje?",
        "formal": "Em que posso ajudar?",
    },
    "escolher_especialidade": {
        "acolhedora": "Que tipo de atendimento você procura? É só tocar em uma opção.",
        "objetiva": "Escolha o tipo de atendimento.",
        "descontraida": "Beleza! Que tipo de atendimento você quer?",
        "formal": "Por gentileza, selecione o tipo de atendimento desejado.",
    },
    "nao_sei_especialidade": {
        "acolhedora": "Se não souber qual escolher, tudo bem: a Clínica geral ou a Geriatria são um bom começo, e o profissional orienta você.",
        "objetiva": "Na dúvida, comece pela Clínica geral ou pela Geriatria.",
        "descontraida": "Ficou na dúvida? Clínica geral ou Geriatria costumam ser um ótimo começo.",
        "formal": "Caso tenha dúvida, recomenda-se iniciar pela Clínica geral ou pela Geriatria.",
    },
    "escolher_clinica": {
        "acolhedora": "Encontrei {lugares} com {especialidade}. Qual você prefere?",
        "objetiva": "{especialidade}: {lugares}. Escolha a clínica.",
        "descontraida": "Achei {lugares} com {especialidade}. Qual te agrada mais?",
        "formal": "Há {lugares} com {especialidade}. Qual prefere?",
    },
    "escolher_servico": {
        "acolhedora": "Na {clinica}, estes são os atendimentos de {especialidade}. Qual deles?",
        "objetiva": "Escolha o serviço.",
        "descontraida": "Na {clinica} tem estas opções. Qual vai ser?",
        "formal": "A {clinica} oferece os seguintes serviços de {especialidade}. Qual deseja?",
    },
    "escolher_horario": {
        "acolhedora": "Estes são os próximos horários livres. Escolha o que for melhor para você, sem pressa.",
        "objetiva": "Horários livres. Escolha um.",
        "descontraida": "Olha só os horários livres. Qual combina com a sua agenda?",
        "formal": "Seguem os próximos horários disponíveis. Selecione o de sua preferência.",
    },
    "sem_horarios": {
        "acolhedora": "Puxa, agora não há horários livres para este atendimento. Que tal ver outra clínica?",
        "objetiva": "Sem horários livres no momento.",
        "descontraida": "Xi, os horários deste atendimento acabaram. Bora ver outra clínica?",
        "formal": "No momento não há horários disponíveis para este serviço.",
    },
    "confirmar": {
        "acolhedora": "Vamos conferir juntos antes de enviar o pedido:",
        "objetiva": "Confira e envie:",
        "descontraida": "Quase lá! Dá uma conferida:",
        "formal": "Por favor, confira os dados antes de enviar a solicitação:",
    },
    "pronto": {
        "acolhedora": "Prontinho! O pedido foi enviado. Agora a clínica vai confirmar, e o aviso aparece aqui no seu painel.",
        "objetiva": "Pedido enviado. Aguarde a confirmação da clínica no painel.",
        "descontraida": "Feito! Pedido enviado. Assim que a clínica confirmar, você fica sabendo pelo painel.",
        "formal": "Solicitação enviada com sucesso. A confirmação da clínica será informada no seu painel.",
    },
    "precisa_entrar": {
        "acolhedora": "Para enviar o pedido, preciso que você entre na sua conta. Se ainda não tem, criar é rapidinho, e depois voltamos para este mesmo ponto.",
        "objetiva": "Entre na sua conta para enviar o pedido.",
        "descontraida": "Para fechar o pedido, entra na sua conta (ou cria uma, é rapidinho). Depois a gente volta pra cá.",
        "formal": "Para concluir a solicitação, é necessário entrar na sua conta.",
    },
    "minhas": {
        "acolhedora": "Estas são as próximas consultas:",
        "objetiva": "Próximas consultas:",
        "descontraida": "Olha o que tem na agenda:",
        "formal": "Seguem as próximas consultas:",
    },
    "minhas_vazio": {
        "acolhedora": "Ainda não há nenhuma consulta marcada. Quer marcar uma agora?",
        "objetiva": "Nenhuma consulta marcada.",
        "descontraida": "Agenda vazia por enquanto! Quer marcar uma?",
        "formal": "Não há consultas agendadas no momento.",
    },
    "cancelar": {
        "acolhedora": "Qual consulta você quer cancelar? Antes de cancelar de verdade, eu mostro tudo para você conferir.",
        "objetiva": "Escolha a consulta para cancelar.",
        "descontraida": "Qual delas você quer cancelar? Calma que antes eu peço para confirmar.",
        "formal": "Selecione a consulta que deseja cancelar. Será solicitada uma confirmação.",
    },
    "cancelar_vazio": {
        "acolhedora": "Não encontrei nenhuma consulta que possa ser cancelada agora.",
        "objetiva": "Nada para cancelar.",
        "descontraida": "Não tem nada para cancelar no momento.",
        "formal": "Não há consultas passíveis de cancelamento.",
    },
    "duvidas": {
        "acolhedora": "Claro! Sobre o que é a sua dúvida?",
        "objetiva": "Escolha a dúvida.",
        "descontraida": "Manda ver! Qual é a dúvida?",
        "formal": "Selecione o assunto da sua dúvida, por gentileza.",
    },
    "nao_entendi": {
        "acolhedora": "Desculpe, não entendi bem. Pode tocar em uma das opções abaixo?",
        "objetiva": "Não entendi. Escolha uma opção.",
        "descontraida": "Opa, essa eu não peguei. Escolhe uma das opções aqui embaixo?",
        "formal": "Não foi possível compreender. Por gentileza, selecione uma das opções.",
    },
    "sintomas": {
        "acolhedora": "Eu não posso dizer o que você tem nem indicar remédios: só um profissional de saúde pode fazer isso. Mas posso ajudar você a marcar uma consulta para alguém avaliar com cuidado.",
        "objetiva": "Não faço diagnósticos nem indico remédios. Posso ajudar a marcar uma consulta.",
        "descontraida": "Diagnóstico e remédio eu não posso dar, isso é com um profissional. Mas te ajudo a marcar a consulta!",
        "formal": "Não estou habilitada a realizar diagnósticos ou indicar medicamentos. Posso auxiliar no agendamento de uma consulta.",
    },
    "sem_permissao_marcar": {
        "acolhedora": "Contas de clínica e de administrador não marcam consultas. Pelo painel você acompanha tudo.",
        "objetiva": "Esta conta não marca consultas.",
        "descontraida": "Por aqui só pacientes e familiares marcam consultas.",
        "formal": "Este tipo de conta não realiza agendamentos.",
    },
}


def falar(chave, personalidade, **dados):
    """Devolve a frase pronta no jeito escolhido, já com os dados trocados."""
    jeito = personalidade if personalidade in PERSONALIDADES else PADRAO
    modelo = FALAS[chave][jeito]

    class Padrao(dict):
        def __missing__(self, chave_faltando):
            return ""

    return modelo.format_map(Padrao(dados))


# ---------------------------------------------------------------------------
# Dúvidas frequentes (respostas verdadeiras sobre como o sistema funciona)
# ---------------------------------------------------------------------------

DUVIDAS = [
    ("como-marcar", "Como marco uma consulta?",
     "Toque em “Quero marcar uma consulta”, escolha o tipo de atendimento, a clínica, o serviço e o horário. "
     "Depois confira e envie. A clínica recebe o pedido e confirma; o aviso aparece no seu painel."),
    ("confirmacao", "Quando a consulta fica confirmada?",
     "Quando a clínica aceitar o pedido. Até lá, ela aparece como “Aguardando a clínica”. "
     "Você vê a mudança em “Minhas consultas” e nos Avisos, no topo da página."),
    ("cancelar", "Como cancelo ou troco o horário?",
     "Em “Minhas consultas”, abra a consulta e toque em “Cancelar” ou “Trocar o horário”. "
     "Antes de cancelar de verdade, o sistema pede para você confirmar. Dá para cancelar até a hora da consulta."),
    ("valor", "A consulta é paga? Como pago?",
     "O A Recepcionista não cobra nada e não recebe pagamentos. Quando a clínica informa um valor, ele aparece no serviço. "
     "O pagamento, se houver, é combinado diretamente com a clínica."),
    ("online", "O que é atendimento online?",
     "É a consulta por vídeo, pelo celular ou computador. A clínica combina com você como será a chamada "
     "(a plataforma não faz a chamada de vídeo)."),
    ("familiar", "Um familiar pode me ajudar?",
     "Pode, se você autorizar. O familiar cria uma conta de familiar e pede acesso com o seu e-mail. "
     "Você decide se ele só vê as consultas ou se também pode marcar e cancelar. Dá para retirar a autorização quando quiser."),
    ("dados", "Meus dados estão seguros?",
     "Pedimos só nome, e-mail e telefone (opcional). A senha é guardada embaralhada, e cada pessoa vê apenas o que tem permissão. "
     "Em “Meus dados” você pode corrigir, baixar ou apagar seus dados. Não pedimos nem guardamos informações de saúde."),
    ("conversa", "Vocês guardam o que eu escrevo aqui?",
     "Não. O que você escreve para a assistente é lido na hora para entender o pedido e depois é descartado."),
    ("demonstracao", "Isto é um serviço de verdade?",
     "É um projeto escolar (TCC) de demonstração. As clínicas marcadas como “demonstração” são fictícias. "
     "Não use para marcar consultas reais."),
]


def buscar_duvida(chave):
    for item in DUVIDAS:
        if item[0] == chave:
            return item
    return None


# ---------------------------------------------------------------------------
# Entender o que a pessoa escreveu
# ---------------------------------------------------------------------------

def normalizar(texto):
    """Minúsculas, sem acentos e sem pontuação: "Não CONSIGO!" → "nao consigo"."""
    texto = unicodedata.normalize("NFKD", texto or "")
    texto = "".join(c for c in texto if not unicodedata.combining(c)).lower()
    texto = re.sub(r"[^a-z0-9 ]+", " ", texto)
    return " ".join(texto.split())


def _tem(texto, termos):
    """Procura cada termo no começo de uma palavra (\\b). "marc" acha "marcar" e "marcação"."""
    return any(re.search(r"\b" + re.escape(normalizar(t)), texto) for t in termos)


SINAIS_EMERGENCIA = [
    "dor no peito", "aperto no peito", "falta de ar", "nao consigo respirar", "dificuldade para respirar",
    "desmai", "infarto", "avc", "derrame", "boca torta", "convuls", "sangrando muito", "muito sangue",
    "hemorragia", "envenen", "overdose", "engoliu", "queimadura grave", "emergencia", "socorro",
    "urgente", "urgencia", "caiu e bateu a cabeca", "inconsciente", "nao acorda",
]
SINAIS_SOFRIMENTO = [
    "suicid", "me matar", "quero morrer", "tirar minha vida", "tirar a minha vida", "acabar com tudo",
    "sem vontade de viver", "nao aguento mais viver", "me machucar",
]
SINAIS_SINTOMA = [
    "dor", "doendo", "doi", "febre", "tosse", "gripe", "resfriado", "tontura", "enjoo", "vomit",
    "pressao alta", "diabete", "remedio", "medicamento", "receita", "diagnost", "o que eu tenho", "sintoma",
]
PALAVRAS = {
    "cancelar": ["cancel", "desmarc", "nao vou poder ir", "nao vou mais"],
    "remarcar": ["remarc", "trocar o horario", "mudar o horario", "trocar de horario", "mudar de dia", "outro dia"],
    "minhas": ["minhas consultas", "minha consulta", "meus agendamentos", "consultas marcadas", "ver consulta",
               "quando e minha", "quando e a minha", "esta confirmad", "foi confirmad"],
    "marcar": ["marc", "agend", "consulta", "atendimento", "horario", "medico", "medica", "doutor", "doutora"],
    "duvidas": ["duvida", "ajuda", "como funciona", "pagar", "pago", "preco", "valor", "custa", "seguro",
                "meus dados", "privacidade", "online", "video", "familiar", "filho", "filha"],
    "ola": ["oi", "ola", "bom dia", "boa tarde", "boa noite", "e ai", "tudo bem"],
}


def menciona_sintoma(texto):
    return _tem(normalizar(texto), SINAIS_SINTOMA)


def entender(texto, especialidades):
    """Descobre a intenção da pessoa.

    Recebe o texto e a lista de especialidades do banco.
    Devolve um par (intenção, especialidade_ou_None). As intenções possíveis são:
    "emergencia", "sofrimento", "especialidade", "cancelar", "remarcar", "minhas",
    "sintomas", "marcar", "duvidas", "ola" e "nao_entendi".
    A ordem dos testes importa: a segurança da pessoa vem sempre primeiro.
    """
    limpo = normalizar(texto)
    if not limpo:
        return "nao_entendi", None
    if _tem(limpo, SINAIS_SOFRIMENTO):
        return "sofrimento", None
    if _tem(limpo, SINAIS_EMERGENCIA):
        return "emergencia", None

    for especialidade in especialidades:
        termos = [especialidade.nome] + especialidade.lista_de_palavras()
        if _tem(limpo, termos):
            return "especialidade", especialidade

    for intencao in ("cancelar", "remarcar", "minhas"):
        if _tem(limpo, PALAVRAS[intencao]):
            return intencao, None
    if _tem(limpo, SINAIS_SINTOMA):
        return "sintomas", None
    for intencao in ("marcar", "duvidas", "ola"):
        if _tem(limpo, PALAVRAS[intencao]):
            return intencao, None
    return "nao_entendi", None
