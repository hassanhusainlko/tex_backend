"""
URL configuration for tex_backend project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView, SpectacularRedocView
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework_simplejwt.authentication import JWTAuthentication

# API docs are public only in DEBUG. In production they require a staff user
# logged into the Django admin (session) or a staff JWT.
DOCS_ACCESS = dict(
    authentication_classes=[SessionAuthentication, JWTAuthentication],
    permission_classes=[AllowAny] if settings.DEBUG else [IsAdminUser],
)

urlpatterns = [
    path("admin/", admin.site.urls),
    # API Docs
    path("api/schema/", SpectacularAPIView.as_view(**DOCS_ACCESS), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema", **DOCS_ACCESS), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema", **DOCS_ACCESS), name="redoc"),
    path("auth/", include("core.urls")),
    path("auth/", include("djoser.urls")),
    path("auth/", include("djoser.urls.jwt")),
    path("profile/", include("profiles.urls")),
    path("orders/", include("orders.urls")),
    path("payments/", include("payments.urls")),
    path("coupons/", include("coupons.urls")),
    path("quotes/", include("quotes.urls")),
    path("team/", include("team.urls")),
]


if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
