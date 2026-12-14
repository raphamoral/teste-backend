FROM python:3.12-slim

# Binário do uv copiado da imagem oficial, em versão fixa.
COPY --from=ghcr.io/astral-sh/uv:0.12.13 /uv /usr/local/bin/uv

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# Dependências primeiro, para aproveitar o cache de camadas.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY . .

# Usuário sem privilégios para rodar a aplicação.
RUN useradd --system --no-create-home app
USER app

EXPOSE 8000

# Sobe com debug desligado (o .env local não entra na imagem). Passe DJANGO_ALLOWED_HOSTS (e, se quiser, DJANGO_SECRET_KEY) na execução.
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000"]
