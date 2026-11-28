from django.urls import path
from .views import create_payment, cashfree_webhook, verify_payment

urlpatterns = [
    path("create/<int:order_id>/", create_payment),
    path("webhook/", cashfree_webhook),
    path("verify/<str:gateway_order_id>/", verify_payment),
]
