from django.urls import path
from .views import (
    ValidateCouponAPIView,
    UserCouponsAPIView,
    CouponDetailAPIView,
    CreateCouponAPIView,
)

urlpatterns = [
    path("validate/", ValidateCouponAPIView.as_view()),
    path("my-coupons/", UserCouponsAPIView.as_view()),
    # "create/" must come before "<str:code>/", otherwise it is swallowed by it.
    path("create/", CreateCouponAPIView.as_view()),
    path("<str:code>/", CouponDetailAPIView.as_view()),
]
