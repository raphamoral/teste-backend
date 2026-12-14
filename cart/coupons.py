from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

from cart.errors import CartError

# A validade segue o calendário do negócio, não o fuso do servidor (UTC no container).
BUSINESS_TZ = ZoneInfo("America/Sao_Paulo")
MAX_CODE_LENGTH = 32


@dataclass(frozen=True)
class Coupon:
    kind: str  # "percent" ou "fixed"
    value: int  # percentual (10 = 10%) ou centavos
    min_cents: int
    expires: date  # válido até o fim deste dia


COUPONS: dict[str, Coupon] = {
    "DEZ10": Coupon("percent", 10, 10_000, date(2030, 12, 31)),
    "MENOS25": Coupon("fixed", 2_500, 15_000, date(2030, 12, 31)),
    "BLACK50": Coupon("percent", 50, 0, date(2025, 11, 30)),
}


def _format_brl(cents: int) -> str:
    reais = f"{cents // 100:,}".replace(",", ".")
    return f"R$ {reais},{cents % 100:02d}"


def apply_coupon(
    code: str,
    subtotal_cents: int,
    today: date | None = None,
    coupons: dict[str, Coupon] = COUPONS,
) -> int:
    """Devolve o desconto em centavos; nunca maior que o subtotal."""
    key = code.strip().upper()
    coupon = coupons.get(key) if len(key) <= MAX_CODE_LENGTH else None
    if coupon is None:
        # Não devolve o texto recebido: ele pode ter qualquer tamanho e conteúdo.
        raise CartError(404, "cupom não encontrado")
    if (today or datetime.now(BUSINESS_TZ).date()) > coupon.expires:
        raise CartError(422, f"cupom expirado: {key}")
    if subtotal_cents < coupon.min_cents:
        raise CartError(
            422,
            f"pedido mínimo para o cupom {key} é {_format_brl(coupon.min_cents)}",
        )
    if coupon.kind == "percent":
        discount = subtotal_cents * coupon.value // 100  # arredonda para baixo
    else:
        discount = coupon.value
    return min(discount, subtotal_cents)
