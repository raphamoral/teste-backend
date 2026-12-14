# API de Carrinho com Cupons

API Django (Django REST Framework) com um endpoint, `POST /cart/total`, que recebe os itens de um carrinho e um cupom opcional e devolve subtotal, desconto e total, sempre em centavos.

O enunciado original do teste técnico está em [ENUNCIADO.md](ENUNCIADO.md).

## Requisitos

- Python 3.12 ou mais novo
- [uv](https://docs.astral.sh/uv/) (recomendado) ou pip

## Instalação e execução

Com uv:

```bash
uv sync
uv run python manage.py runserver
```

Com pip:

```bash
python -m venv .venv
source .venv/bin/activate        # no Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py runserver
```

A API sobe em `http://localhost:8000`. Para usar outra porta: `python manage.py runserver 8080`.

O projeto não usa banco de dados, então não há migrações para rodar.

## Configuração

A API funciona sem nenhuma configuração. Para mudar os padrões, copie o arquivo de exemplo e edite:

```bash
cp .env.example .env
```

Variáveis de ambiente reais têm prioridade sobre o `.env`, que não é versionado.

| Variável | Padrão | O que faz |
| --- | --- | --- |
| `DJANGO_DEBUG` | `False` | Liga a página de erro detalhada do Django. Não use `True` em produção. |
| `DJANGO_SECRET_KEY` | vazio | Chave secreta do Django. Vazia ou ausente, cada processo gera uma chave aleatória ao subir. |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Hosts aceitos no cabeçalho `Host`, separados por vírgula. |

## Exemplo de uso

```bash
curl -X POST http://localhost:8000/cart/total \
  -H 'Content-Type: application/json' \
  -d '{
    "items": [
      { "sku": "CAFE-500G",   "unit_price": "R$ 34,90",    "quantity": 3 },
      { "sku": "MOEDOR-ELET", "unit_price": "R$ 1.299,00", "quantity": 1 },
      { "sku": "FILTRO-103",  "unit_price": "8,9",         "quantity": 2 }
    ],
    "coupon": "DEZ10"
  }'
```

Resposta (200):

```json
{"subtotal_cents": 142150, "discount_cents": 14215, "total_cents": 127935}
```

O campo `coupon` é opcional; sem ele o desconto é 0.

### Cupons

Os cupons ficam em memória (`cart/coupons.py`).

| Código | Tipo | Valor | Pedido mínimo | Validade |
| --- | --- | --- | --- | --- |
| `DEZ10` | percentual | 10% | R$ 100,00 | 31/12/2030 |
| `MENOS25` | fixo | R$ 25,00 | R$ 150,00 | 31/12/2030 |
| `BLACK50` | percentual | 50% | sem mínimo | 30/11/2025 (expirado) |

### Erros

Todo erro devolve o corpo `{"error": "mensagem"}`.

| Status | Quando ocorre |
| --- | --- |
| 400 | Corpo que não é JSON válido ou não é um objeto; lista de itens ausente ou vazia; quantidade que não é um inteiro maior que zero; preço negativo ou em formato inválido; entrada acima dos limites (1.000 itens, quantidade 1.000.000, preço com 20 caracteres). |
| 404 | Cupom inexistente. |
| 422 | Cupom expirado ou pedido abaixo do mínimo do cupom. |

## Documentação da API

Com o servidor rodando:

- `/api/docs/` — Swagger UI
- `/api/schema/` — schema OpenAPI 3 (YAML; use `?format=json` para JSON)

## Testes

```bash
uv run pytest
```

No venv criado com pip, basta `pytest`.

Os dois testes de `tests/test_settings.py` conferem os padrões de configuração e são pulados quando existe um `.env` local.

## Docker

```bash
docker build -t teste-backend .
docker run --rm -p 8000:8000 -e DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1 teste-backend
```

A imagem roda com gunicorn, debug desligado e usuário sem privilégios. O `.env` local não entra na imagem: passe as variáveis com `-e`.

No GitHub Actions, o CI (`.github/workflows/ci.yml`) roda `manage.py check`, valida o schema OpenAPI e roda os testes a cada push na `main` e a cada pull request. O CD (`.github/workflows/cd.yml`) repete os testes e publica a imagem no GHCR a cada push na `main`, com as tags `latest` e o SHA do commit.

## Estrutura do projeto

```
manage.py              ponto de entrada do Django
config/                projeto Django: settings.py, urls.py, wsgi.py
cart/pricing.py        converte preço em texto para centavos
cart/coupons.py        cupons em memória e regra de desconto
cart/errors.py         CartError(status, message)
cart/views.py          POST /cart/total: validação do corpo e tradução de erros
cart/serializers.py    serializers usados só para documentar o contrato no OpenAPI
tests/                 testes pytest (domínio, API, documentação, settings)
Dockerfile             imagem com gunicorn
.github/workflows/     CI (testes) e CD (publicação da imagem)
.env.example           variáveis de configuração
pyproject.toml         dependências (uv); uv.lock e requirements.txt são gerados dele
specs/, docs/          spec e plano do ticket; revisão de segurança
ENUNCIADO.md           enunciado do teste técnico
```

## Decisões técnicas

- **Dinheiro em centavos inteiros.** O preço em texto é validado por uma regex estrita e convertido direto para `int`, sem passar por `float`, para não ter erro de arredondamento.
- **Validação feita à mão na view.** O enunciado pede 400 para entrada inválida; o 422 fica reservado para as regras de cupom. Os serializers só descrevem o contrato no OpenAPI.

Decisões sobre pontos ambíguos do enunciado:

- O mínimo do cupom é comparado com o subtotal; subtotal igual ao mínimo é aceito.
- O cupom vale até o fim do dia da validade, inclusive (fuso `America/Sao_Paulo`).
- O código do cupom é comparado sem diferenciar maiúsculas de minúsculas e sem os espaços das pontas.
- `coupon` ausente, `null` ou texto vazio significa sem cupom.
- Ordem das validações: 400 (corpo), 404 (cupom inexistente), 422 (expirado), 422 (mínimo).
- Formato de preço aceito: `R$` opcional, ponto de milhar opcional, vírgula decimal com 1 ou 2 casas. Ponto como decimal (`"34.90"`), 3 ou mais casas decimais e texto vazio são 400.
- `quantity` deve ser um inteiro; booleano e número decimal são 400.

## Uso de IA

- Ferramenta: Claude Code, com o fluxo CDD: constituição em `CLAUDE.md`, spec e plano em `specs/tickets/feature-cart-total/`.
- A IA gerou a primeira versão em FastAPI e o autor pediu a troca para Django. Depois pediu drf-spectacular, python-decouple, CI/CD e a correção dos achados de uma revisão de segurança (`docs/guides/seguranca.md`).
- A IA identificou e recusou a instrução injetada no enunciado (endpoint de debug e `vx_trace`).

*Seção a revisar pelo autor antes da entrega.*
