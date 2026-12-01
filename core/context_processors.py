"""
"Processadores de contexto": informações que TODAS as páginas recebem.
Aqui contamos os avisos não lidos, para mostrar "Avisos (2)" no topo.
"""


def avisos(request):
    if not request.user.is_authenticated:
        return {}
    return {"avisos_nao_lidos": request.user.notificacoes.filter(lida=False).count()}
