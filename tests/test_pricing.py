from datetime import date

import pytest

from cart.coupons import Coupon, apply_coupon
from cart.errors import CartError
from cart.pricing import parse_price_to_cents


@pytest.mark.parametrize(
    "text, cents",
    [
        ("R$ 34,90", 3490),
        ("R$ 1.299,00", 129900),
        ("8,9", 890),
        ("10", 1000),
        ("R$1.234.567,89", 123456789),
        ("  0,05 ", 5),
    ],
)
def test_parse_price(text, cents):
    assert parse_price_to_cents(text) == cents


@pytest.mark.parametrize("text", ["abc", "", "-5,00", "34.90", "1,234", "1.29,00", None, 10])
def test_parse_price_invalid(text):
    with pytest.raises(CartError) as exc:
        parse_price_to_cents(text)
    assert exc.value.status == 400


def test_percent_rounds_down():
    assert apply_coupon("DEZ10", 12255, today=date(2026, 1, 1)) == 1225


def test_coupon_valid_on_expiry_day_and_expired_after():
    assert apply_coupon("BLACK50", 1000, today=date(2025, 11, 30)) == 500
    with pytest.raises(CartError) as exc:
        apply_coupon("BLACK50", 1000, today=date(2025, 12, 1))
    assert exc.value.status == 422


def test_discount_never_exceeds_subtotal():
    coupons = {"GRANDE": Coupon("fixed", 5000, 0, date(2030, 12, 31))}
    assert apply_coupon("GRANDE", 1200, today=date(2026, 1, 1), coupons=coupons) == 1200
