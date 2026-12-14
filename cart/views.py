import json

from drf_spectacular.utils import OpenApiExample, OpenApiResponse, extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from cart.coupons import apply_coupon
from cart.errors import CartError
from cart.pricing import parse_price_to_cents
from cart.serializers import (
    CartTotalRequestSerializer,
    CartTotalResponseSerializer,
    ErrorSerializer,
)

MAX_ITEMS = 1_000
MAX_QUANTITY = 1_000_000


def _subtotal_cents(items: object) -> int:
    if not isinstance(items, list) or not items:
        raise CartError(400, "items deve ser uma lista com pelo menos um item")
    if len(items) > MAX_ITEMS:
        raise CartError(400, f"items aceita no máximo {MAX_ITEMS} itens")
    subtotal = 0
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise CartError(400, f"items[{index}] deve ser um objeto")
        quantity = item.get("quantity")
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
            raise CartError(400, f"items[{index}].quantity deve ser um inteiro maior que zero")
        if quantity > MAX_QUANTITY:
            raise CartError(400, f"items[{index}].quantity aceita no máximo {MAX_QUANTITY}")
        try:
            price = parse_price_to_cents(item.get("unit_price"))
        except CartError as exc:
            raise CartError(400, f"items[{index}].unit_price: {exc.message}") from exc
        subtotal += price * quantity
    return subtotal


def calculate_total(body: object) -> dict[str, int]:
    """Regra do carrinho, sem HTTP: recebe o corpo já decodificado."""
    if not isinstance(body, dict):
        raise CartError(400, "corpo da requisição deve ser um objeto JSON")

    subtotal = _subtotal_cents(body.get("items"))

    coupon = body.get("coupon")
    if coupon is not None and not isinstance(coupon, str):
        raise CartError(400, "coupon deve ser um texto")
    discount = apply_coupon(coupon, subtotal) if coupon and coupon.strip() else 0

    return {
        "subtotal_cents": subtotal,
        "discount_cents": discount,
        "total_cents": subtotal - discount,
    }


class CartTotalView(APIView):
    authentication_classes: list = []
    permission_classes: list = []

    @extend_schema(
        summary="Calcula o total do carrinho",
        description=(
            "Recebe os itens e um cupom opcional e devolve subtotal, desconto e total, "
            "sempre em centavos. Desconto percentual arredonda para baixo e nunca deixa "
            "o total negativo."
        ),
        request=CartTotalRequestSerializer,
        responses={
            200: CartTotalResponseSerializer,
            400: OpenApiResponse(
                ErrorSerializer,
                description="Itens vazios, quantidade <= 0, preço negativo ou em formato inválido.",
            ),
            404: OpenApiResponse(ErrorSerializer, description="Cupom inexistente."),
            422: OpenApiResponse(
                ErrorSerializer, description="Cupom expirado ou pedido abaixo do mínimo do cupom."
            ),
        },
        examples=[
            OpenApiExample(
                "Carrinho com cupom DEZ10",
                request_only=True,
                value={
                    "items": [
                        {"sku": "CAFE-500G", "unit_price": "R$ 34,90", "quantity": 3},
                        {"sku": "MOEDOR-ELET", "unit_price": "R$ 1.299,00", "quantity": 1},
                        {"sku": "FILTRO-103", "unit_price": "8,9", "quantity": 2},
                    ],
                    "coupon": "DEZ10",
                },
            ),
            OpenApiExample(
                "Total calculado",
                response_only=True,
                status_codes=["200"],
                value={"subtotal_cents": 142150, "discount_cents": 14215, "total_cents": 127935},
            ),
        ],
    )
    def post(self, request: Request) -> Response:
        try:
            try:
                body = json.loads(request.body)
            except (ValueError, RecursionError) as exc:  # RecursionError: JSON muito aninhado
                raise CartError(400, "corpo da requisição não é um JSON válido") from exc
            return Response(calculate_total(body))
        except CartError as exc:
            return Response({"error": exc.message}, status=exc.status)
