"""Settings mínimos: API sem banco, sem sessões e sem templates."""

from pathlib import Path

from decouple import Csv, config
from django.core.management.utils import get_random_secret_key

BASE_DIR = Path(__file__).resolve().parent.parent

# Configuração fora do código (python-decouple): variáveis de ambiente têm
# prioridade; na falta delas, vale o arquivo .env local, que não é versionado.
# Seguro por padrão: debug só liga com DJANGO_DEBUG=True.
DEBUG = config("DJANGO_DEBUG", default=False, cast=bool)

# Nenhuma chave no repositório. A API não assina nada (sem sessão nem cookies),
# então, sem DJANGO_SECRET_KEY, uma chave aleatória por processo é suficiente.
SECRET_KEY = config("DJANGO_SECRET_KEY", default="") or get_random_secret_key()

ALLOWED_HOSTS = config("DJANGO_ALLOWED_HOSTS", default="localhost,127.0.0.1", cast=Csv())

INSTALLED_APPS = ["rest_framework", "drf_spectacular", "cart"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",  # nosniff, referrer-policy etc.
    "django.middleware.common.CommonMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {}  # dados em memória (enunciado)

# Só para a página do Swagger UI (template do drf-spectacular).
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "APP_DIRS": True}]

REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    # API pública e sem usuários: nada de django.contrib.auth.
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
}

SPECTACULAR_SETTINGS = {
    "TITLE": "API de Carrinho com Cupons",
    "DESCRIPTION": "Calcula subtotal, desconto e total de um carrinho, em centavos.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

USE_TZ = True
TIME_ZONE = "America/Sao_Paulo"
