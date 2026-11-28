from django.conf import settings
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

COOKIE_NAME = "refresh_token"
# Must cover BOTH /auth/jwt/refresh/ and /auth/jwt/blacklist/ so the browser
# sends the cookie to logout too (otherwise logout never revokes the token).
COOKIE_PATH = "/auth/jwt/"
LEGACY_COOKIE_PATH = "/auth/jwt/refresh/"
COOKIE_SECURE = not settings.DEBUG
COOKIE_SAMESITE = "Lax"  # adjust as needed (Lax/Strict/None)

class CookieTokenObtainPairView(TokenObtainPairView):
    """
    Login: set refresh token as HttpOnly cookie and return access token in JSON.
    """
    throttle_scope = "login"

    def finalize_response(self, request, response, *args, **kwargs):
        # call parent to construct response data
        response = super().finalize_response(request, response, *args, **kwargs)

        refresh = response.data.get("refresh")
        if refresh:
            # set cookie
            response.set_cookie(
                COOKIE_NAME,
                refresh,
                httponly=True,
                secure=COOKIE_SECURE,
                samesite=COOKIE_SAMESITE,
                path=COOKIE_PATH,
                max_age=int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds())
            )
            # remove from JSON body so JS can't read it
            response.data.pop("refresh", None)

        return response


class CookieTokenRefreshView(TokenRefreshView):
    """
    Read the refresh token from an HttpOnly cookie instead of request.data.
    Also rotate cookie if a new refresh is returned (when ROTATE_REFRESH_TOKENS=True).
    """
    def post(self, request, *args, **kwargs):
        refresh_token = request.COOKIES.get(COOKIE_NAME)
        if not refresh_token:
            return Response({"detail": "Authentication credentials were not provided."}, status=status.HTTP_401_UNAUTHORIZED)

        serializer = TokenRefreshSerializer(data={"refresh": refresh_token})
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as e:
            raise InvalidToken(e.args[0])

        data = serializer.validated_data  # contains 'access' and maybe 'refresh' if rotation enabled
        response = Response(data, status=status.HTTP_200_OK)

        # If rotation returns a new refresh token, set it in cookie and remove from body
        new_refresh = data.get("refresh")
        if new_refresh:
            response.set_cookie(
                COOKIE_NAME,
                new_refresh,
                httponly=True,
                secure=COOKIE_SECURE,
                samesite=COOKIE_SAMESITE,
                path=COOKIE_PATH,
                max_age=int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds())
            )
            response.data.pop("refresh", None)

        return response


class CookieTokenBlacklistLogoutView(APIView):
    """
    Logout: blacklist existing refresh token (if any) and delete cookie.
    Works from the cookie alone, so it succeeds even if the access token expired.
    """
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        refresh_token = request.COOKIES.get(COOKIE_NAME)
        if refresh_token:
            try:
                token = RefreshToken(refresh_token)
                token.blacklist()  # requires token_blacklist app installed
            except TokenError:
                pass  # already expired / blacklisted / malformed

        response = Response({"detail": "Logged out"}, status=status.HTTP_200_OK)
        response.delete_cookie(COOKIE_NAME, path=COOKIE_PATH, samesite=COOKIE_SAMESITE)
        # Clear cookies issued before the path change as well.
        response.delete_cookie(COOKIE_NAME, path=LEGACY_COOKIE_PATH, samesite=COOKIE_SAMESITE)
        return response