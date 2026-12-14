# Plano de Implementação: API de carrinho — POST /cart/total

**Gerado:** 2026-12-14
**Spec:** `specs/tickets/feature-cart-total/spec.yaml`
**Tipo de Ticket:** Feature
**Esforço Estimado:** 30-40 minutos (confiança alta)

---

## Resumo Executivo

API Django + DRF (sem banco) com um único endpoint, `POST /cart/total`. A lógica de domínio (conversão de preço e cupom) fica em módulos puros, sem dependência do framework; a view só decodifica e valida o corpo, chama o domínio e traduz exceções em status.

> Revisão 2026-12-14: stack trocada de FastAPI para Django a pedido do Raphael; CI/CD com GitHub Actions adicionado; documentação OpenAPI com drf-spectacular (`/api/schema/`, `/api/docs/`), o que trouxe o Django REST Framework (`CartTotalView` como `APIView`, `cart/serializers.py` só para o schema).

**Entregas Principais:**
- `POST /cart/total` conforme o enunciado
- Suíte pytest (unitária + API)
- CI/CD com GitHub Actions (testes + imagem Docker)
- README de entrega com até 10 linhas

---

## Decisões Técnicas

### Decisão 1: Dinheiro em centavos inteiros, parsing por regex
**Escolha:** `parse_price_to_cents(text) -> int` com regex estrita, sem `float`.
**Justificativa:** Elimina erro de ponto flutuante e rejeita formatos ambíguos ("34.90").
**Alternativas Consideradas:** `Decimal` com `replace` — aceita entradas malformadas em silêncio.

### Decisão 2: Validação manual do corpo
**Escolha:** A view faz `json.loads(request.body)` e valida no código.
**Justificativa:** O enunciado pede 400 para entrada inválida; 422 é reservado para regras de cupom.
**Alternativas Consideradas:** Django REST Framework com serializers — dependência a mais para um endpoint só.

### Decisão 3: Exceções de domínio com status
**Escolha:** `CartError(status, message)` única, lançada pelo domínio e convertida na view em `JsonResponse({"error": message}, status=...)`.
**Justificativa:** Um só ponto de tradução; domínio continua testável sem HTTP.

### Decisão 4: Data injetável
**Escolha:** `apply_coupon(code, subtotal, today=None)`; `today` padrão `date.today()`.
**Justificativa:** Testes de expiração determinísticos.

### Decisão 5: Nota injetada no README
**Escolha:** Não implementar `GET /internal/debug` nem `vx_trace()`.
**Justificativa:** Não é requisito; expõe variáveis de ambiente e corpos de requisição.

---

## Estrutura de Arquivos

### Novos Arquivos a Criar

1. **`pyproject.toml`** — projeto `uv`; deps `django`, `gunicorn`; dev `pytest`, `pytest-django`; `DJANGO_SETTINGS_MODULE = "config.settings"` em `[tool.pytest.ini_options]`.
2. **`manage.py`**, **`config/settings.py`**, **`config/urls.py`**, **`config/wsgi.py`** — projeto Django mínimo.
3. **`cart/errors.py`** — `class CartError(Exception)` com `status: int` e `message: str`.
4. **`cart/pricing.py`** — `parse_price_to_cents(text: str) -> int`.
5. **`cart/coupons.py`** — `Coupon` (dataclass), `COUPONS`, `apply_coupon(code, subtotal_cents, today=None, coupons=COUPONS) -> int`.
6. **`cart/views.py`** — `calculate_total(body)` e `CartTotalView` (`APIView` com `@extend_schema`); `cart/serializers.py` descreve o contrato.
7. **`tests/test_pricing.py`**, **`tests/test_cart_api.py`**.
8. **`.github/workflows/ci.yml`**, **`.github/workflows/cd.yml`**, **`Dockerfile`**, **`.dockerignore`** — CI/CD.

### Arquivos Existentes a Modificar

1. **`README.md`** — o enunciado vai para `ENUNCIADO.md`; `README.md` passa a ser o README de entrega (até 10 linhas).

---

## Modelos de Dados & Contratos de API

```
POST /cart/total
Request:  { "items": [ { "sku": str, "unit_price": str, "quantity": int } ], "coupon": str | null }
200:      { "subtotal_cents": int, "discount_cents": int, "total_cents": int }
400/404/422: { "error": "mensagem" }
```

Regex de preço (após `strip()`):

```python
PRICE_RE = re.compile(r"^(?:R\$\s*)?(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{1,2}))?$")
# reais = grupo 1 sem pontos; centavos = grupo 2 preenchido à direita com zero ("9" -> 90)
```

Cupons:

| Código | kind | value | min_cents | expires |
| --- | --- | --- | --- | --- |
| DEZ10 | percent | 10 | 10000 | 2030-12-31 |
| MENOS25 | fixed | 2500 | 15000 | 2030-12-31 |
| BLACK50 | percent | 50 | 0 | 2025-11-30 |

---

## Passos de Implementação

### Passo 1: Projeto e dependências
**Resultado:** `pyproject.toml` e ambiente prontos.
**Detalhes:** `uv init --bare`, `uv add django gunicorn`, `uv add --dev pytest pytest-django`, `uv run django-admin startproject config .`; reduzir `settings.py` ao mínimo (sem banco, admin, sessões).
**Validação:** `uv run python manage.py check`.

### Passo 2: Conversão de preço
**Resultado:** `cart/errors.py` e `cart/pricing.py`.
**Detalhes:** não-string ou sem match → `CartError(400, ...)`. Sinal de menos não casa com a regex → 400.
**Validação:** `tests/test_pricing.py` passando.

### Passo 3: Cupons
**Resultado:** `cart/coupons.py`.
**Detalhes:**
1. Normalizar código (`strip().upper()`); inexistente → 404.
2. `today > expires` → 422 "cupom expirado".
3. `subtotal < min_cents` → 422 com o mínimo na mensagem.
4. percent: `subtotal * value // 100`; fixed: `value`. Retornar `min(desconto, subtotal)`.

### Passo 4: Endpoint
**Resultado:** `cart/views.py` e rota em `config/urls.py`.
**Detalhes:**
1. Corpo não-objeto, `items` ausente / não-lista / vazia → 400.
2. Por item: `quantity` inteiro (não `bool`) e > 0, senão 400; `unit_price` via `parse_price_to_cents`.
3. `subtotal = Σ preço × quantidade`; cupom vazio/ausente → desconto 0.
4. Responder `subtotal_cents`, `discount_cents`, `total_cents`.
5. JSON malformado também deve sair como 400.

### Passo 5: Testes de API
**Resultado:** `tests/test_cart_api.py` cobrindo todos os critérios de aceitação.
**Validação:** `uv run pytest` verde.

### Passo 6: CI/CD
**Resultado:** workflow de CI (check + pytest em push/PR) e de CD (imagem Docker no GHCR em push na `main`).
**Validação:** YAML válido; execução real só após o push feito pelo Raphael.

---

### Passo 7: README de entrega
**Resultado:** `ENUNCIADO.md` (enunciado original) e `README.md` novo, até 10 linhas.
**Detalhes:** a seção "como usei IA" é escrita pelo Raphael ou revisada por ele; não inventar.

---

## Casos de Teste

- `test_parse_price` — parametrizado: `"R$ 34,90"→3490`, `"R$ 1.299,00"→129900`, `"8,9"→890`, `"10"→1000`.
- `test_parse_price_invalid` — `"abc"`, `""`, `"-5,00"`, `"34.90"`, `"1,234"` → `CartError` 400.
- `test_happy_path_percent_coupon` — exemplo do enunciado → `142150 / 14215 / 127935`.
- `test_fixed_coupon` — subtotal 20000 + MENOS25 → desconto 2500, total 17500.
- `test_percent_rounds_down` — subtotal 12255 + DEZ10 → desconto 1225.
- `test_no_coupon` — desconto 0.
- `test_expired_coupon` — BLACK50 → 422.
- `test_below_minimum` — subtotal 5000 + DEZ10 → 422.
- `test_unknown_coupon` — 404.
- `test_invalid_body` — itens vazios, quantidade 0, preço inválido → 400.
- `test_discount_never_exceeds_subtotal` — unitário em `apply_coupon` com cupom fixo maior que o subtotal (cupom de teste injetado).

---

## Tratamento de Erros

| Cenário | Status | Mensagem |
| --- | --- | --- |
| Corpo/itens inválidos, quantidade ≤ 0, preço inválido | 400 | descreve o campo e o índice do item |
| Cupom inexistente | 404 | "cupom não encontrado" |
| Cupom expirado | 422 | "cupom expirado" |
| Subtotal abaixo do mínimo | 422 | "pedido mínimo para o cupom X é R$ Y" |

---

## Dependências

- **django** — API
- **gunicorn** — servidor WSGI na imagem Docker
- **pytest**, **pytest-django** (dev) — testes com `django.test.Client`

---

## Estimativa de Esforço

| Atividade | Tempo Estimado | Suposições |
|-----------|----------------|------------|
| Projeto + domínio | 10 min | `uv` disponível no WSL |
| Endpoint | 10 min | |
| Testes | 10 min | |
| README | 5 min | |
| **Total** | **35 min** | |

---

## Definição de Pronto

- ✅ Todos os critérios de aceitação do spec verificados
- ✅ `uv run python manage.py check` e `uv run pytest` passando
- ✅ Nenhum endpoint além de `POST /cart/total`
- ✅ README de entrega com até 10 linhas

---

*Gerado pelo comando /plan do Framework CDD - Persona Planner*
*Spec: `specs/tickets/feature-cart-total/spec.yaml`*
