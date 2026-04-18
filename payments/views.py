import hmac
import hashlib
import base64
import requests
from django.conf import settings
from rest_framework.decorators import api_view, permission_classes, authentication_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from orders.models import Order
from .models import Payment
from coupons.services import record_coupon_usage
from django.utils import timezone


@api_view(["POST"])
def create_payment(request, order_id):

    try:
        order = Order.objects.get(id=order_id)
    except Order.DoesNotExist:
        return Response({"error": "Order not found"}, status=404)

    if order.final_amount is None:
        return Response(
            {"error": "Admin has not set the final amount for this order yet."},
            status=400,
        )

    payment_type = request.data.get("payment_type")

    if payment_type == "token":
        amount = order.token_amount
    elif payment_type == "final":
        amount = order.remaining_amount
    else:
        return Response({"error": "Invalid payment type. Use 'token' or 'final'."}, status=400)

    payload = {
        "order_id": f"order_{order.id}_{payment_type}",
        "order_amount": float(amount),
        "order_currency": "INR",
        "customer_details": {
            "customer_id": str(order.user.id),
            "customer_email": order.user.email,
            "customer_phone": "9999999999",
        },
    }

    headers = {
        "x-client-id": settings.CASHFREE_APP_ID,
        "x-client-secret": settings.CASHFREE_SECRET_KEY,
        "Content-Type": "application/json",
    }

    response = requests.post(
        settings.CASHFREE_BASE_URL,
        json=payload,
        headers=headers,
    )

    data = response.json()

    Payment.objects.create(
        order=order,
        payment_type=payment_type,
        amount=amount,
        gateway_order_id=data.get("order_id"),
    )

    return Response(
        {
            "payment_session_id": data.get("payment_session_id"),
            "order_id": data.get("order_id"),
        }
    )


def _verify_cashfree_signature(request):
    """Verify the Cashfree webhook signature using HMAC-SHA256."""
    timestamp = request.headers.get("x-webhook-timestamp", "")
    received_signature = request.headers.get("x-webhook-signature", "")

    if not timestamp or not received_signature:
        return False

    raw_body = request.body.decode("utf-8")
    message = timestamp + raw_body

    expected = base64.b64encode(
        hmac.new(
            settings.CASHFREE_SECRET_KEY.encode("utf-8"),
            message.encode("utf-8"),
            hashlib.sha256,
        ).digest()
    ).decode("utf-8")

    return hmac.compare_digest(expected, received_signature)


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def cashfree_webhook(request):

    if not _verify_cashfree_signature(request):
        return Response({"error": "Invalid signature"}, status=400)

    data = request.data

    if data.get("type") != "PAYMENT_SUCCESS_WEBHOOK":
        return Response({"status": "ignored"})

    payment_data = data.get("data", {})
    cf_order_id = payment_data.get("order", {}).get("order_id")
    cf_payment_id = payment_data.get("payment", {}).get("cf_payment_id")

    try:
        payment = Payment.objects.get(gateway_order_id=cf_order_id)
    except Payment.DoesNotExist:
        return Response({"error": "Payment not found"}, status=404)

    payment.status = "success"
    payment.gateway_payment_id = cf_payment_id
    payment.paid_at = timezone.now()
    payment.save()

    order = payment.order

    if payment.payment_type == "token":
        order.payment_status = "partially_paid"
        order.status = "confirmed"

        if order.applied_coupon:
            coupon = order.applied_coupon
            if coupon.coupon_type == "percentage":
                discount = (coupon.discount / 100) * order.final_amount
                if coupon.max_discount:
                    discount = min(discount, coupon.max_discount)
            else:
                discount = coupon.discount
            discount = min(discount, order.final_amount)
            record_coupon_usage(coupon, order.user, str(order.id), discount)

    elif payment.payment_type == "final":
        order.payment_status = "paid"
        order.status = "delivered"

    order.save(update_fields=["payment_status", "status"])

    return Response({"status": "success"})
