"""
Ponto de entrada usado por servidores web na hora de publicar o site.
No desenvolvimento local (runserver) vocês não precisam mexer aqui.
"""
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

application = get_wsgi_application()
