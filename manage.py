#!/usr/bin/env python
"""
manage.py — o "controle remoto" do Django.

Você não precisa editar este arquivo. Ele é usado no terminal, por exemplo:
    python manage.py runserver      (liga o site no seu computador)
    python manage.py migrate        (cria/atualiza as tabelas do banco)
    python manage.py createsuperuser (cria a conta de administrador)
"""
import os
import sys


def main():
    # Diz ao Django onde estão as configurações do projeto (pasta config/).
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Não foi possível importar o Django. Verifique se o ambiente virtual "
            "está ativado (o terminal deve mostrar '(.venv)') e se você rodou "
            "'pip install -r requirements.txt'. Veja o README, passos 4 e 5."
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
