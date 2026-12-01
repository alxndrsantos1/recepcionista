"""
Ponto de entrada alternativo (ASGI) para servidores web.
Não é usado no desenvolvimento local; existe porque o Django espera encontrá-lo.
"""
import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

application = get_asgi_application()
