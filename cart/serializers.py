"""Serializers usados só para documentar o contrato no OpenAPI (drf-spectacular).

A validação real é feita à mão em `cart.views`, porque o enunciado pede 400 com
mensagem clara e preços em texto no formato brasileiro.
"""

from rest_framework import serializers


class CartItemSerializer(serializers.Serializer):
    sku = serializers.CharField(help_text="Código do produto.")
    unit_price = serializers.CharField(
        help_text="Preço unitário em texto no formato brasileiro, ex.: 'R$ 1.299,00' ou '8,9'."
    )
    quantity = serializers.IntegerField(min_value=1, help_text="Quantidade, inteiro maior que zero.")


class CartTotalRequestSerializer(serializers.Serializer):
    items = CartItemSerializer(many=True, allow_empty=False)
    coupon = serializers.CharField(
        required=False,
        allow_null=True,
        help_text="Código do cupom (opcional): DEZ10, MENOS25 ou BLACK50.",
    )


class CartTotalResponseSerializer(serializers.Serializer):
    subtotal_cents = serializers.IntegerField(help_text="Soma dos itens, em centavos.")
    discount_cents = serializers.IntegerField(help_text="Desconto aplicado, em centavos.")
    total_cents = serializers.IntegerField(help_text="Subtotal menos desconto, em centavos.")


class ErrorSerializer(serializers.Serializer):
    error = serializers.CharField(help_text="Mensagem explicando o erro.")
