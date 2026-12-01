"""
Proteção contra "adivinhação de senha" (força bruta).

Depois de 5 tentativas erradas para o mesmo e-mail, vindas do mesmo
computador, o login fica bloqueado por 15 minutos. Isso vale para a tela
"Entrar" e também para o /admin.

Os contadores ficam no "cache" do Django (memória do servidor). Não usamos
nenhum serviço externo. Se o servidor for reiniciado, os contadores zeram.
"""
from django.contrib.auth.backends import ModelBackend
from django.core.cache import cache

MAXIMO_TENTATIVAS = 5
BLOQUEIO_SEGUNDOS = 15 * 60


def _chave(request, email):
    ip = request.META.get("REMOTE_ADDR", "sem-ip") if request is not None else "sem-ip"
    return f"login-falhas:{ip}:{(email or '').strip().lower()}"


def esta_bloqueado(request, email):
    return cache.get(_chave(request, email), 0) >= MAXIMO_TENTATIVAS


def registrar_falha(request, email):
    chave = _chave(request, email)
    cache.add(chave, 0, BLOQUEIO_SEGUNDOS)
    try:
        cache.incr(chave)
    except ValueError:  # a chave expirou entre o add e o incr
        cache.set(chave, 1, BLOQUEIO_SEGUNDOS)


def limpar_falhas(request, email):
    cache.delete(_chave(request, email))


class BackendComLimiteDeTentativas(ModelBackend):
    """Igual ao login padrão do Django, mas conta as tentativas erradas."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        email = username if username is not None else kwargs.get("email")
        if esta_bloqueado(request, email):
            return None
        usuario = super().authenticate(request, username=username, password=password, **kwargs)
        if usuario is None:
            registrar_falha(request, email)
        else:
            limpar_falhas(request, email)
        return usuario
