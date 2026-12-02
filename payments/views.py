import base64
import hashlib
import hmac
import logging
import time
from decimal import Decimal, InvalidOperation
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from uuid import uuid4

import requests
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
    throttle_classes,
)
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from core.services import process_referral_reward
from coupons.services import record_coupon_usage
from orders.models import Order
from .models import Payment

logger = logging.getLogger(__name__)

# Which order status each payment type is allowed in, and where it moves the order.
PAYMENT_FLOW = {
    "token": {
        "required_status": "awaiting_token_payment",
        "next_status": "confirmed",
        "next_payment_status": "partially_paid",
    },
    "final": {
        "required_status": "awaiting_final_payment",
        "next_status": "delivered",
        "next_payment_status": "paid",
    },
}

WEBHOOK_MAX_AGE_SECONDS = 300
CASHFREE_TIMEOUT_SECONDS = 15
PLACEHOLDER_PHONE = "9999999999"


def _cashfree_headers():
    return {
        "x-client-id": settings.CASHFREE_APP_ID,
        "x-client-secret": settings.CASHFREE_SECRET_KEY,
        "x-api-version": settings.CASHFREE_API_VERSION,  # required by Cashfree PG API
        "Content-Type": "application/json",
    }


def _build_return_url(base_url, order, payment_type, gateway_order_id):
    """
    Frontend return page URL with everything it needs:
      order_id    -> OUR order id (the page loads /orders/orders/<order_id>/)
      type        -> token | final
      cf_order_id -> Cashfree's order id (the page calls /payments/verify/<cf_order_id>/)
    Any query string already in the setting is kept, but these keys win.
    """
    parts = urlsplit(base_url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    query.update(
        {"order_id": str(order.id), "type": payment_type, "cf_order_id": gateway_order_id}
    )
    return urlunsplit(parts._replace(query=urlencode(query)))


def _customer_phone(user):
    profile = getattr(user, "profile", None)
    phone = getattr(profile, "mobile_number", None) if profile else None
    return phone or PLACEHOLDER_PHONE


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def create_payment(request, order_id):

    # Only the owner may pay for an order; anything else is a 404 so order ids
    # belonging to other users are not confirmed to exist.
    order = Order.objects.filter(id=order_id, user=request.user).select_related("user").first()
    if order is None:
        return Response({"error": "Order not found"}, status=404)

    payment_type = request.data.get("payment_type")
    flow = PAYMENT_FLOW.get(payment_type)
    if flow is None:
        return Response({"error": "Invalid payment type. Use 'token' or 'final'."}, status=400)

    if order.status != flow["required_status"]:
        return Response(
            {"error": f"Order is not awaiting a {payment_type} payment."},
            status=400,
        )

    amount = order.token_amount if payment_type == "token" else order.remaining_amount
    if amount is None or amount <= 0:
        return Response({"error": "Order amount has not been set."}, status=400)

    # Unique per attempt so a retry is not rejected by Cashfree as a duplicate.
    gateway_order_id = f"order_{order.id}_{payment_type}_{uuid4().hex[:8]}"

    payload = {
        "order_id": gateway_order_id,
        "order_amount": float(amount),
        "order_currency": "INR",
        "customer_details": {
            "customer_id": str(order.user.id),
            "customer_email": order.user.email,
            "customer_phone": _customer_phone(order.user),
        },
    }

    # Where Cashfree sends the user after checkout, and where it posts the webhook.
    order_meta = {}
    if settings.CASHFREE_RETURN_URL:
        order_meta["return_url"] = _build_return_url(
            settings.CASHFREE_RETURN_URL, order, payment_type, gateway_order_id
        )
    if settings.CASHFREE_NOTIFY_URL:
        order_meta["notify_url"] = settings.CASHFREE_NOTIFY_URL
    if order_meta:
        payload["order_meta"] = order_meta

    try:
        response = requests.post(
            settings.CASHFREE_BASE_URL,
            json=payload,
            headers=_cashfree_headers(),
            timeout=CASHFREE_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        data = response.json()
    except requests.HTTPError as exc:
        # Cashfree's error body ({"code", "message", "type"}) says what went wrong,
        # e.g. "authentication Failed" for bad keys. It contains no secrets.
        logger.error(
            "Cashfree order creation failed for order %s: HTTP %s %s",
            order.id, exc.response.status_code, exc.response.text[:500],
        )
        return Response({"error": "Payment gateway unavailable. Please try again."}, status=502)
    except (requests.RequestException, ValueError):
        logger.exception("Cashfree order creation failed for order %s", order.id)
        return Response({"error": "Payment gateway unavailable. Please try again."}, status=502)

    Payment.objects.create(
        order=order,
        payment_type=payment_type,
        amount=amount,
        gateway_order_id=gateway_order_id,
    )

    return Response(
        {
            "payment_session_id": data.get("payment_session_id"),
            "order_id": order.id,                    # our order id
            "gateway_order_id": gateway_order_id,    # Cashfree's order id
        }
    )


def _verify_cashfree_signature(request):
    """Verify the Cashfree webhook signature (HMAC-SHA256) and timestamp freshness."""
    timestamp = request.headers.get("x-webhook-timestamp", "")
    received_signature = request.headers.get("x-webhook-signature", "")

    if not timestamp or not received_signature:
        return False

    # Reject stale (replayed) webhooks. Cashfree sends epoch milliseconds.
    try:
        ts = int(timestamp)
    except ValueError:
        return False
    if ts > 1_000_000_000_000:
        ts = ts / 1000
    if abs(time.time() - ts) > WEBHOOK_MAX_AGE_SECONDS:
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


def _to_decimal(value):
    try:
        return Decimal(str(value)).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        return None


# Outcomes of _apply_gateway_result()
RESULT_NOT_FOUND = "not_found"
RESULT_ALREADY_PROCESSED = "already_processed"
RESULT_FAILED = "failed"
RESULT_AMOUNT_MISMATCH = "amount_mismatch"
RESULT_SUCCESS = "success"


def _apply_gateway_result(gateway_order_id, succeeded, paid_amount, cf_payment_id):
    """
    Single place where a Cashfree payment result is applied to our records.
    Used by both the webhook and the verify endpoint, so whichever arrives
    first confirms the payment and the other becomes a no-op.

    Returns (result, payment).
    """
    with transaction.atomic():
        payment = (
            Payment.objects.select_for_update()
            .select_related("order", "order__applied_coupon", "order__user")
            .filter(gateway_order_id=gateway_order_id)
            .first()
        )
        if payment is None:
            return RESULT_NOT_FOUND, None

        # Idempotency: never process a payment twice.
        if payment.status == "success":
            return RESULT_ALREADY_PROCESSED, payment

        if not succeeded:
            payment.status = "failed"
            payment.gateway_payment_id = cf_payment_id
            payment.save(update_fields=["status", "gateway_payment_id"])
            return RESULT_FAILED, payment

        paid = _to_decimal(paid_amount)
        if paid is None or paid != payment.amount:
            logger.warning(
                "Cashfree amount mismatch for payment %s: expected %s, got %s",
                payment.id, payment.amount, paid_amount,
            )
            payment.status = "failed"
            payment.gateway_payment_id = cf_payment_id
            payment.save(update_fields=["status", "gateway_payment_id"])
            return RESULT_AMOUNT_MISMATCH, payment

        payment.status = "success"
        payment.gateway_payment_id = str(cf_payment_id) if cf_payment_id is not None else None
        payment.paid_at = timezone.now()
        payment.save(update_fields=["status", "gateway_payment_id", "paid_at"])

        order = Order.objects.select_for_update().get(pk=payment.order_id)
        flow = PAYMENT_FLOW[payment.payment_type]

        # Only advance the order from the state this payment was meant for;
        # never move an order backwards (e.g. delivered -> confirmed).
        if order.status != flow["required_status"]:
            logger.warning(
                "Payment %s succeeded but order %s is in status %s; not advancing.",
                payment.id, order.id, order.status,
            )
            return RESULT_SUCCESS, payment

        order.payment_status = flow["next_payment_status"]
        order.status = flow["next_status"]
        order.save(update_fields=["payment_status", "status"])

        if payment.payment_type == "token":
            if order.applied_coupon:
                record_coupon_usage(
                    order.applied_coupon,
                    order.user,
                    str(order.id),
                    order.discount_amount or Decimal("0.00"),
                )
            # Referral rewards are earned by a real paying customer, not by signing up.
            process_referral_reward(order.user)

    return RESULT_SUCCESS, payment


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([])  # authenticated by signature; Cashfree may send bursts/retries
def cashfree_webhook(request):
    """Server-to-server notification from Cashfree (configure its URL in the dashboard)."""

    if not _verify_cashfree_signature(request):
        return Response({"error": "Invalid signature"}, status=400)

    data = request.data
    event_type = data.get("type")
    if event_type not in ("PAYMENT_SUCCESS_WEBHOOK", "PAYMENT_FAILED_WEBHOOK"):
        return Response({"status": "ignored"})

    payment_data = data.get("data", {}) or {}
    payment_info = payment_data.get("payment") or {}

    result, _ = _apply_gateway_result(
        gateway_order_id=(payment_data.get("order") or {}).get("order_id"),
        succeeded=event_type == "PAYMENT_SUCCESS_WEBHOOK",
        paid_amount=payment_info.get("payment_amount"),
        cf_payment_id=payment_info.get("cf_payment_id"),
    )

    if result == RESULT_NOT_FOUND:
        return Response({"error": "Payment not found"}, status=404)
    if result == RESULT_ALREADY_PROCESSED:
        return Response({"status": "already processed"})
    if result == RESULT_FAILED:
        return Response({"status": "recorded"})
    if result == RESULT_AMOUNT_MISMATCH:
        return Response({"error": "Amount mismatch"}, status=400)
    return Response({"status": "success"})


def _payment_status_response(payment, result=None):
    order = payment.order
    return Response(
        {
            "result": result,
            "payment_status": payment.status,
            "transaction_id": payment.gateway_payment_id,
            "paid_at": payment.paid_at,
            "order_id": order.id,
            "order_status": order.status,
            "order_payment_status": order.payment_status,
        }
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def verify_payment(request, gateway_order_id):
    """
    Called by the frontend when the user returns from Cashfree checkout.

    Asks Cashfree directly whether the order was paid, instead of waiting for
    the webhook (which can be delayed, lost, or — in local development —
    unable to reach this server at all). Safe to call repeatedly.
    """
    payment = (
        Payment.objects.select_related("order")
        .filter(gateway_order_id=gateway_order_id, order__user=request.user)
        .first()
    )
    if payment is None:
        return Response({"error": "Payment not found"}, status=404)

    if payment.status == "success":
        return _payment_status_response(payment, RESULT_ALREADY_PROCESSED)

    try:
        response = requests.get(
            f"{settings.CASHFREE_BASE_URL.rstrip('/')}/{gateway_order_id}/payments",
            headers=_cashfree_headers(),
            timeout=CASHFREE_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        attempts = response.json()
    except requests.HTTPError as exc:
        logger.error(
            "Cashfree payment lookup failed for %s: HTTP %s %s",
            gateway_order_id, exc.response.status_code, exc.response.text[:500],
        )
        return Response({"error": "Could not reach the payment gateway."}, status=502)
    except (requests.RequestException, ValueError):
        logger.exception("Cashfree payment lookup failed for %s", gateway_order_id)
        return Response({"error": "Could not reach the payment gateway."}, status=502)

    if not isinstance(attempts, list):
        attempts = []

    successful = next((a for a in attempts if a.get("payment_status") == "SUCCESS"), None)
    if successful is None:
        # Not paid (yet). Don't mark it failed: the user may retry within the
        # same Cashfree session, and a late webhook can still confirm it.
        payment.refresh_from_db()
        latest = attempts[0].get("payment_status") if attempts else None
        response = _payment_status_response(payment, "not_paid")
        response.data["gateway_status"] = latest
        return response

    result, payment = _apply_gateway_result(
        gateway_order_id=gateway_order_id,
        succeeded=True,
        paid_amount=successful.get("payment_amount"),
        cf_payment_id=successful.get("cf_payment_id"),
    )
    payment.refresh_from_db()
    payment.order.refresh_from_db()
    return _payment_status_response(payment, result)
