from django.conf import settings
from rest_framework import exceptions
from rest_framework.authentication import BaseAuthentication
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


class CookieJWTAuthentication(BaseAuthentication):
    """Reads the access token from an HttpOnly cookie.

    For unsafe methods the request must also send X-CSRF-Token, which must match the
    non-HttpOnly cosmara_csrf cookie. Browsers send cookies automatically, so this is what
    stops another site from making requests on the user's behalf.
    """

    def authenticate(self, request):
        from apps.accounts.models import User

        token = request.COOKIES.get(settings.ACCESS_COOKIE)
        if not token:
            return None

        if request.method in UNSAFE_METHODS:
            header = request.headers.get("X-CSRF-Token", "")
            cookie = request.COOKIES.get(settings.CSRF_COOKIE, "")
            if not header or header != cookie:
                raise exceptions.PermissionDenied("CSRF check failed.")

        try:
            validated = AccessToken(token)
        except TokenError:
            raise exceptions.AuthenticationFailed("Session expired.")

        try:
            user = User.objects.get(pk=validated["user_id"], is_active=True)
        except (User.DoesNotExist, KeyError, ValueError):
            raise exceptions.AuthenticationFailed("Session is no longer valid.")
        return user, validated

    def authenticate_header(self, request):
        return "Cookie"
