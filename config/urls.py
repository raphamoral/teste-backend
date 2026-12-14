from django.urls import path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from cart.views import CartTotalView

urlpatterns = [
    path("cart/total", CartTotalView.as_view(), name="cart-total"),
    # Documentação OpenAPI (drf-spectacular)
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
]
