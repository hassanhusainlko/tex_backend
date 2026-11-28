from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from orders.permissions import IsPlatformAdmin
from .models import Coupon
from .serializers import CouponValidationSerializer, CouponSerializer
from .services import validate_coupon, INVALID_COUPON_MESSAGE


def coupon_error_message(exc):
    return exc.messages[0] if getattr(exc, "messages", None) else INVALID_COUPON_MESSAGE


class ValidateCouponAPIView(APIView):

    permission_classes = [IsAuthenticated]
    throttle_scope = "coupon"

    def post(self, request):

        serializer = CouponValidationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            result = validate_coupon(
                code=serializer.validated_data["code"],
                user=request.user,
                order_amount=serializer.validated_data["order_amount"],
            )
        except DjangoValidationError as e:
            return Response({"error": coupon_error_message(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            {
                "coupon": result["coupon"].code,
                "discount": result["discount"],
                "final_price": result["final_price"],
            },
            status=status.HTTP_200_OK,
        )


class UserCouponsAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        coupons = Coupon.objects.filter(assigned_to=request.user, is_active=True)
        serializer = CouponSerializer(coupons, many=True)
        return Response(serializer.data)


class CouponDetailAPIView(APIView):

    permission_classes = [IsAuthenticated]
    throttle_scope = "coupon"

    def get(self, request, code):
        # Users may only look up public coupons or ones assigned to them.
        coupon = (
            Coupon.objects.filter(code=code)
            .filter(Q(assigned_to__isnull=True) | Q(assigned_to=request.user))
            .first()
        )
        if coupon is None:
            return Response({"error": "Coupon not found"}, status=status.HTTP_404_NOT_FOUND)

        return Response(CouponSerializer(coupon).data)


class CreateCouponAPIView(APIView):

    permission_classes = [IsAuthenticated, IsPlatformAdmin]

    def post(self, request):

        serializer = CouponSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
