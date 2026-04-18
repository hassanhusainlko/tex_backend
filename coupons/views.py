from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from .serializers import CouponValidationSerializer, CouponSerializer
from .services import validate_coupon
from .models import Coupon
from rest_framework.permissions import IsAdminUser

class ValidateCouponAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request):

        serializer = CouponValidationSerializer(data=request.data)

        if serializer.is_valid():

            code = serializer.validated_data["code"]
            order_amount = serializer.validated_data["order_amount"]

            try:
                result = validate_coupon(
                    code=code,
                    user=request.user,
                    order_amount=order_amount
                )

                return Response(
                    {
                        "coupon": result["coupon"].code,
                        "discount": result["discount"],
                        "final_price": result["final_price"]
                    },
                    status=status.HTTP_200_OK
                )

            except Exception as e:
                return Response(
                    {"error": str(e)},
                    status=status.HTTP_400_BAD_REQUEST
                )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    


class UserCouponsAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        coupons = Coupon.objects.filter(
            assigned_to=request.user,
            is_active=True
        )

        serializer = CouponSerializer(coupons, many=True)

        return Response(serializer.data)
    


class CouponDetailAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request, code):

        try:
            coupon = Coupon.objects.get(code=code)
        except Coupon.DoesNotExist:
            return Response(
                {"error": "Coupon not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = CouponSerializer(coupon)

        return Response(serializer.data)



class CreateCouponAPIView(APIView):

    permission_classes = [IsAdminUser]

    def post(self, request):

        serializer = CouponSerializer(data=request.data)

        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)