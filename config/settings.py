"""
Configurações do projeto A Recepcionista.

Este arquivo diz ao Django:
- quais "apps" (partes do sistema) existem;
- onde ficam as páginas HTML, o CSS e as imagens;
- qual banco de dados usar;
- idioma, fuso horário e regras de segurança.

Segredos (como a SECRET_KEY) NÃO ficam escritos aqui. Eles vêm do arquivo
.env, que existe só no computador de vocês e nunca vai para o GitHub.
"""
import os
import sys
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

# BASE_DIR = a pasta principal do projeto (onde está o manage.py).
BASE_DIR = Path(__file__).resolve().parent.parent

# Lê o arquivo .env e coloca seus valores nas "variáveis de ambiente".
load_dotenv(BASE_DIR / ".env")


# ---------------------------------------------------------------------------
# Segurança
# ---------------------------------------------------------------------------

# A SECRET_KEY assina sessões e formulários. Se alguém descobrir, pode se
# passar por um usuário logado. Por isso ela fica no .env.
SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise ImproperlyConfigured(
        "A variável SECRET_KEY não foi encontrada. Crie o arquivo .env a partir "
        "do .env.example e coloque uma chave nele (README, passo 7)."
    )

# DEBUG=True mostra páginas de erro detalhadas. Use só durante o desenvolvimento.
DEBUG = os.getenv("DEBUG", "False").strip().lower() in ("true", "1", "sim")

# Endereços pelos quais o site pode ser acessado.
ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv("ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")
    if host.strip()
]

# No Render, o endereço público (ex.: a-recepcionista.onrender.com) vem nesta
# variável. Ele é liberado automaticamente, junto com a proteção de formulários.
CSRF_TRUSTED_ORIGINS = []
RENDER_EXTERNAL_HOSTNAME = os.getenv("RENDER_EXTERNAL_HOSTNAME")
if RENDER_EXTERNAL_HOSTNAME:
    ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)
    CSRF_TRUSTED_ORIGINS.append(f"https://{RENDER_EXTERNAL_HOSTNAME}")


# ---------------------------------------------------------------------------
# Apps: as partes do sistema
# ---------------------------------------------------------------------------

INSTALLED_APPS = [
    # Apps que já vêm com o Django
    "django.contrib.admin",         # painel administrativo em /admin
    "django.contrib.auth",          # login, senhas e permissões
    "django.contrib.contenttypes",
    "django.contrib.sessions",      # lembra quem está logado
    "django.contrib.messages",      # mensagens como "Conta criada"
    "django.contrib.staticfiles",   # CSS, JavaScript e imagens
    # Apps do A Recepcionista
    "core",           # página inicial, painel e páginas gerais
    "usuarios",       # contas, cadastro, login e perfis
    "clinicas",       # clínicas, profissionais, serviços e horários
    "agendamentos",   # pedidos de consulta, histórico e notificações
    "assistente",     # assistente virtual guiada
]

# Camadas que toda requisição atravessa. Várias delas são de segurança:
# CsrfViewMiddleware protege formulários contra envio falsificado (CSRF) e
# XFrameOptionsMiddleware impede que o site seja aberto escondido dentro de outro.
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # entrega os arquivos estáticos em produção
    "core.middleware.CabecalhosDeSeguranca",  # CSP e Permissions-Policy (core/middleware.py)
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        # Todas as páginas HTML ficam na pasta templates/ da raiz do projeto.
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.avisos",  # número de avisos não lidos no topo
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


# ---------------------------------------------------------------------------
# Banco de dados
# No computador de vocês: SQLite (um arquivo chamado db.sqlite3).
# No Render: PostgreSQL, cujo endereço vem na variável DATABASE_URL.
# ---------------------------------------------------------------------------

if os.getenv("DATABASE_URL"):
    import dj_database_url

    DATABASES = {"default": dj_database_url.config(conn_max_age=600, conn_health_checks=True)}
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

# Usamos um modelo de usuário próprio (usuarios/models.py), com login por e-mail
# e tipo de conta. Isso precisa ser definido ANTES da primeira migração.
AUTH_USER_MODEL = "usuarios.Usuario"


# ---------------------------------------------------------------------------
# Senhas: o Django guarda apenas o "hash" (uma versão embaralhada e
# irreversível) e recusa senhas fracas com as regras abaixo.
# ---------------------------------------------------------------------------

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# SÓ durante os testes automáticos ("python manage.py test"): usamos um hash de
# senha rápido, porque o PBKDF2 é lento DE PROPÓSITO (para dificultar ataques) e
# deixaria os testes muito demorados. O site de verdade continua usando o PBKDF2.
if len(sys.argv) > 1 and sys.argv[1] == "test":
    PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# Login por e-mail que também conta as tentativas erradas: depois de 5 erros,
# o login daquele e-mail fica pausado por 15 minutos (usuarios/seguranca.py).
AUTHENTICATION_BACKENDS = ["usuarios.seguranca.BackendComLimiteDeTentativas"]

# Para onde mandar a pessoa antes e depois do login.
LOGIN_URL = "usuarios:entrar"
LOGIN_REDIRECT_URL = "core:painel"
LOGOUT_REDIRECT_URL = "core:home"

# A sessão expira depois de 8 horas, pensando em computadores compartilhados.
SESSION_COOKIE_AGE = 60 * 60 * 8

# Página amigável quando um formulário expira (proteção CSRF).
CSRF_FAILURE_VIEW = "core.views.erro_csrf"

# Proteções que só fazem sentido quando o site estiver publicado com HTTPS.
# No computador de vocês (http://127.0.0.1) deixe USAR_HTTPS=False no .env.
if os.getenv("USAR_HTTPS", "False").strip().lower() in ("true", "1", "sim"):
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Os cookies de sessão e de CSRF não podem ser lidos por JavaScript nem enviados
# por outros sites em formulários escondidos.
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"

# "Cache" em memória: usado para contar tentativas de login. Não precisa instalar nada.
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# Classes CSS das mensagens ("Conta criada", erros etc.).
from django.contrib.messages import constants as mensagens  # noqa: E402

MESSAGE_TAGS = {mensagens.ERROR: "error", mensagens.WARNING: "warning", mensagens.INFO: "info", mensagens.SUCCESS: "success"}


# ---------------------------------------------------------------------------
# Idioma e horário
# ---------------------------------------------------------------------------

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True


# ---------------------------------------------------------------------------
# Arquivos estáticos (CSS, JavaScript, imagens)
# ---------------------------------------------------------------------------

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

# Em produção, o WhiteNoise comprime os arquivos e coloca um código no nome
# (estilo.a1b2c3.css) para o navegador sempre pegar a versão nova.
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": (
            "django.contrib.staticfiles.storage.StaticFilesStorage"
            if DEBUG or (len(sys.argv) > 1 and sys.argv[1] == "test")
            else "whitenoise.storage.CompressedManifestStaticFilesStorage"
        )
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
