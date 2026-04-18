from django.urls import path
from .views import create_payment, cashfree_webhook

urlpatterns = [
    path("create/<int:order_id>/", create_payment),
    path("webhook/", cashfree_webhook),
]
