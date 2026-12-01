"""
Decoradores de permissão.

Um decorador é uma linha com @ colocada em cima de uma view. Ele roda ANTES
da view e decide se a pessoa pode entrar. Exemplo:

    @somente("clinica")
    def minha_agenda(request): ...

Se a pessoa não entrou na conta, vai para o login.
Se entrou, mas a conta é de outro tipo, recebe a página "Acesso não permitido" (403).
"""
from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied


def somente(*tipos):
    def decorador(view):
        @wraps(view)
        def protegida(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if request.user.tipo not in tipos:
                raise PermissionDenied("Esta página não é para o seu tipo de conta.")
            return view(request, *args, **kwargs)

        return protegida

    return decorador
