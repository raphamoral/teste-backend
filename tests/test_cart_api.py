import pytest
from django.test import Client

client = Client()


def post(items, coupon=None):
    body = {"items": items}
    if coupon is not None:
        body["coupon"] = coupon
    return client.post("/cart/total", data=body, content_type="application/json")


def item(price, quantity=1, sku="SKU"):
    return {"sku": sku, "unit_price": price, "quantity": quantity}


def test_happy_path_percent_coupon():
    response = post(
        [
            item("R$ 34,90", 3, "CAFE-500G"),
            item("R$ 1.299,00", 1, "MOEDOR-ELET"),
            item("8,9", 2, "FILTRO-103"),
        ],
        "DEZ10",
    )
    assert response.status_code == 200
    assert response.json() == {
        "subtotal_cents": 142150,
        "discount_cents": 14215,
        "total_cents": 127935,
    }


def test_fixed_coupon():
    response = post([item("R$ 200,00")], "MENOS25")
    assert response.status_code == 200
    assert response.json() == {
        "subtotal_cents": 20000,
        "discount_cents": 2500,
        "total_cents": 17500,
    }


def test_no_coupon_has_zero_discount():
    response = post([item("R$ 50,00", 2)])
    assert response.status_code == 200
    assert response.json() == {
        "subtotal_cents": 10000,
        "discount_cents": 0,
        "total_cents": 10000,
    }


def test_expired_coupon_returns_422():
    response = post([item("R$ 200,00")], "BLACK50")
    assert response.status_code == 422
    assert "expirado" in response.json()["error"]


def test_below_minimum_returns_422():
    response = post([item("R$ 50,00")], "DEZ10")
    assert response.status_code == 422
    assert "R$ 100,00" in response.json()["error"]


def test_order_equal_to_minimum_is_accepted():
    response = post([item("R$ 100,00")], "DEZ10")
    assert response.status_code == 200
    assert response.json()["discount_cents"] == 1000


def test_unknown_coupon_returns_404():
    response = post([item("R$ 200,00")], "NAOEXISTE")
    assert response.status_code == 404


@pytest.mark.parametrize(
    "items",
    [
        [],
        [item("R$ 10,00", 0)],
        [item("R$ 10,00", -1)],
        [item("R$ 10,00", 1.5)],
        [item("-5,00")],
        [item("dez reais")],
        [{"sku": "X", "quantity": 1}],
    ],
)
def test_invalid_items_return_400(items):
    assert post(items).status_code == 400


def test_missing_items_and_malformed_json_return_400():
    assert client.post("/cart/total", data={}, content_type="application/json").status_code == 400
    response = client.post("/cart/total", data="{não é json", content_type="application/json")
    assert response.status_code == 400


def test_huge_numbers_return_400_not_500():
    assert post([item("9" * 5000)]).status_code == 400
    assert post([item("R$ 10,00", 10**4200)]).status_code == 400
    raw = '{"items":[{"sku":"A","unit_price":"1,00","quantity":' + "9" * 5000 + "}]}"
    assert client.post("/cart/total", data=raw, content_type="application/json").status_code == 400
    assert post([item("1,00")] * 1001).status_code == 400


def test_deeply_nested_json_returns_400():
    raw = "[" * 100_000
    assert client.post("/cart/total", data=raw, content_type="application/json").status_code == 400


def test_unknown_coupon_is_not_echoed_back():
    response = post([item("R$ 200,00")], "X" * 10_000)
    assert response.status_code == 404
    assert response.json() == {"error": "cupom não encontrado"}


def test_security_headers_are_sent():
    response = post([item("R$ 10,00")])
    assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_only_post_is_allowed():
    assert client.get("/cart/total").status_code == 405
