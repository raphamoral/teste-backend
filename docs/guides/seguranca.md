# Análise de Segurança — `POST /cart/total`

> Revisão do código em `cart/`, `config/`, `Dockerfile` e `.github/workflows/` (dez/2026).
> Achados marcados com **[verificado]** foram reproduzidos com `django.test.Client`.

## Resumo

| # | Severidade | Achado | Arquivo |
|---|---|---|---|
| 1 | **Alta** | `DEBUG=True` e `SECRET_KEY` conhecida por padrão, inclusive na imagem Docker | `config/settings.py:9-10` |
| 2 | **Média** | Números gigantes derrubam a requisição com 500 | `cart/pricing.py:17`, `cart/views.py:25` |
| 3 | **Média** | JSON profundamente aninhado causa 500 (`RecursionError`) | `cart/views.py:56` |
| 4 | Baixa | Enumeração de cupons sem limite de tentativas (404 × 422) | `cart/coupons.py:37-47` |
| 5 | Baixa | Sem `SecurityMiddleware` (faltam `nosniff`, HSTS, etc.) | `config/settings.py:14` |
| 6 | Baixa | Expiração do cupom usa o fuso do servidor, não `TIME_ZONE` | `cart/coupons.py:40` |
| 7 | Baixa | Cadeia de suprimentos: `uv:latest` e actions por tag | `Dockerfile:4`, `.github/workflows/*.yml` |

O que já está bem: sem banco (sem injeção SQL), sem sessão/cookies (o `csrf_exempt` não abre CSRF),
somente o endpoint do enunciado, corpo limitado a 2,5 MB pelo Django (`DATA_UPLOAD_MAX_MEMORY_SIZE`),
dinheiro em `int`, regex de preço ancorada e sem backtracking catastrófico, container sem root,
workflows com `permissions: contents: read`.

---

## 1. DEBUG ligado e SECRET_KEY fixa por padrão — Alta [verificado]

```python
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
```

O padrão é inseguro: quem roda a imagem sem passar `DJANGO_DEBUG=0` sobe em modo debug.
Com `DEBUG=True`:

- qualquer 500 (ver itens 2 e 3) devolve a página técnica com **traceback, código-fonte, settings e
  variáveis locais** — confirmado que o HTML contém `Traceback` e `SECRET_KEY`;
- qualquer 404 lista as rotas da aplicação.

A `SECRET_KEY` padrão é pública (está no repositório). Hoje nada é assinado, mas qualquer uso futuro
de `signing`, tokens ou sessões herdaria uma chave conhecida.

**Correção:** inverter o padrão — `DEBUG` desligado salvo `DJANGO_DEBUG=1`; em produção, falhar ao
subir sem `DJANGO_SECRET_KEY` (ou definir `ENV DJANGO_DEBUG=0` no `Dockerfile`).

## 2. Números gigantes causam 500 — Média [verificado]

O Python limita a conversão `str ↔ int` a 4.300 dígitos (`sys.set_int_max_str_digits`). O código
converte e serializa inteiros sem limite de tamanho:

- `unit_price` com 5.000 dígitos → `int()` em `parse_price_to_cents` lança `ValueError`, que **não é
  `CartError`** → 500.
- `unit_price` e `quantity` com ~4.200 dígitos cada passam na validação, mas o subtotal (~8.400
  dígitos) não pode ser serializado pelo `JsonResponse` → 500.
- Com ~4.000 dígitos a API responde 200 com um "subtotal" absurdo.

Impacto: erro 500 sob demanda (combinado com o item 1, vaza o traceback) e resultados sem sentido
de negócio.

**Correção:** limitar o tamanho na entrada — por exemplo, `\d{1,9}` na regex de preço e
`quantity <= 10_000` — e devolver 400.

## 3. JSON aninhado causa 500 — Média [verificado]

`json.loads("[" * 100000 + "]" * 100000)` lança `RecursionError`, que não é `ValueError`; o
`except ValueError` em `cart_total` não captura → 500 (e traceback com DEBUG ligado).

**Correção:** capturar `RecursionError` junto com `ValueError` e responder 400.

## 4. Enumeração de cupons — Baixa

Cupom inexistente → 404; cupom existente fora da regra → 422 com a mensagem do pedido mínimo. Sem
limite de requisições, dá para testar códigos em massa e descobrir quais existem. O status 404 é
exigido pelo enunciado, então a mitigação fica fora do código: rate limit no proxy/gateway.

O código do cupom também é refletido na mensagem de erro sem limite de tamanho (até ~2,5 MB). Como a
resposta é `application/json`, o risco de XSS é baixo; limitar `coupon` a, por exemplo, 32
caracteres resolve.

## 5. Cabeçalhos de segurança ausentes — Baixa

`MIDDLEWARE` só tem `CommonMiddleware`. Faltam `X-Content-Type-Options: nosniff`,
`Referrer-Policy` e, atrás de HTTPS, HSTS. Como a API reflete texto do usuário (item 4), o
`nosniff` é a proteção mais relevante.

**Correção:** adicionar `django.middleware.security.SecurityMiddleware` (já envia `nosniff` por
padrão) e configurar `SECURE_*` conforme o deploy.

## 6. Expiração do cupom no fuso errado — Baixa (integridade de negócio)

`date.today()` usa o relógio local do processo. No container o fuso é UTC, não
`America/Sao_Paulo`: o cupom expira às 21h do último dia (horário de Brasília) em vez de meia-noite.

**Correção:** `django.utils.timezone.localdate()` na view, passando como `today` para
`apply_coupon` (a função já aceita a data injetada).

## 7. Cadeia de suprimentos — Baixa

- `COPY --from=ghcr.io/astral-sh/uv:latest` — imagem mutável; um `latest` comprometido entra no
  build. Fixar versão (idealmente digest `@sha256:`).
- Actions referenciadas por tag (`@v7`, `@v4`); tags podem ser movidas. Fixar por SHA de commit,
  principalmente no CD, que tem `packages: write`.
- `.dockerignore` não exclui `.env`/`*.env`; um arquivo de segredos local iria para a imagem
  pública via `COPY . .`.

---

## Como reproduzir

```bash
# 500 por número gigante
curl -s -o /dev/null -w '%{http_code}\n' -X POST localhost:8000/cart/total \
  -H 'Content-Type: application/json' \
  -d "{\"items\":[{\"unit_price\":\"$(printf '9%.0s' {1..5000})\",\"quantity\":1}]}"

# 500 por aninhamento
python3 -c 'print("["*100000 + "]"*100000)' | curl -s -o /dev/null -w '%{http_code}\n' \
  -X POST localhost:8000/cart/total -H 'Content-Type: application/json' --data-binary @-
```

Ambos devem responder **400** depois das correções; vale transformá-los em testes em
`tests/test_cart_api.py`.
