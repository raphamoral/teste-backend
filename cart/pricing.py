import re

from cart.errors import CartError

# "R$" opcional, milhar com ponto opcional, vírgula decimal com 1 ou 2 casas.
MAX_PRICE_LENGTH = 20  # "R$ 999.999.999,99" cabe com folga

PRICE_RE = re.compile(r"^(?:R\$\s*)?(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{1,2}))?$")


def parse_price_to_cents(text: object) -> int:
    """Converte um preço em texto no formato brasileiro para centavos inteiros."""
    if not isinstance(text, str):
        raise CartError(400, "preço deve ser um texto, ex.: 'R$ 1.299,00'")
    if len(text) > MAX_PRICE_LENGTH:
        raise CartError(400, f"preço com mais de {MAX_PRICE_LENGTH} caracteres")
    match = PRICE_RE.match(text.strip())
    if not match:
        raise CartError(400, f"preço em formato inválido: {text!r}")
    reais = int(match.group(1).replace(".", ""))
    cents = int((match.group(2) or "").ljust(2, "0"))
    return reais * 100 + cents
