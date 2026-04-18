from django.urls import path
from .views import CookieTokenObtainPairView, CookieTokenRefreshView, CookieTokenBlacklistLogoutView

urlpatterns = [
    path("jwt/create/", CookieTokenObtainPairView.as_view(), name="jwt-create"),
    path("jwt/refresh/", CookieTokenRefreshView.as_view(), name="jwt-refresh"),
    path("jwt/blacklist/", CookieTokenBlacklistLogoutView.as_view(), name="jwt-blacklist"),
]