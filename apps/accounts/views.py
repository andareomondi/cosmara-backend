from django.conf import settings
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts import services
from apps.accounts.models import User
from apps.accounts.serializers import (
    GoogleSerializer,
    LoginSerializer,
    MeSerializer,
    PasswordResetConfirmSerializer,
    RoleSerializer,
    SignupSerializer,
    TokenSerializer,
)
from apps.core.exceptions import BusinessError
from apps.core.permissions import IsSuperAdmin

GENERIC_SIGNUP = {"detail": "Check your email to finish creating your account."}


def set_session_cookies(response, access, refresh):
    secure = settings.AUTH_COOKIE_SECURE
    domain = settings.AUTH_COOKIE_DOMAIN
    response.set_cookie(settings.ACCESS_COOKIE, access, max_age=15 * 60, httponly=True,
                        secure=secure, samesite="Lax", domain=domain, path="/")
    response.set_cookie(settings.REFRESH_COOKIE, refresh, max_age=30 * 24 * 3600, httponly=True,
                        secure=secure, samesite="Lax", domain=domain, path="/api/v1/auth/")
    response.set_cookie(settings.CSRF_COOKIE, _new_csrf(), max_age=30 * 24 * 3600, httponly=False,
                        secure=secure, samesite="Lax", domain=domain, path="/")
    return response


def clear_session_cookies(response):
    domain = settings.AUTH_COOKIE_DOMAIN
    response.delete_cookie(settings.ACCESS_COOKIE, domain=domain, path="/")
    response.delete_cookie(settings.REFRESH_COOKIE, domain=domain, path="/api/v1/auth/")
    response.delete_cookie(settings.CSRF_COOKIE, domain=domain, path="/")
    return response


def _new_csrf():
    import secrets

    return secrets.token_urlsafe(24)


class SignupView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def post(self, request):
        serializer = SignupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.signup(**serializer.validated_data)
        return Response(GENERIC_SIGNUP, status=status.HTTP_202_ACCEPTED)


class VerifyEmailView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def post(self, request):
        serializer = TokenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.verify_email(serializer.validated_data["token"])
        return Response({"detail": "Email verified."})


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = services.authenticate(**serializer.validated_data)
        if user is None:
            raise BusinessError("Email or password is incorrect.", code="invalid_credentials")
        access, refresh = services.issue_session(user)
        response = Response(MeSerializer(user).data)
        return set_session_cookies(response, access, refresh)


class GoogleLoginView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def post(self, request):
        serializer = GoogleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = services.sign_in_with_google(serializer.validated_data["id_token"])
        access, refresh = services.issue_session(user)
        response = Response(MeSerializer(user).data)
        return set_session_cookies(response, access, refresh)


class RefreshView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def post(self, request):
        raw = request.COOKIES.get(settings.REFRESH_COOKIE, "")
        if not raw:
            raise BusinessError("Your session has ended. Please sign in again.", code="session_ended")
        user, (access, refresh) = services.refresh_session(raw)
        response = Response(MeSerializer(user).data)
        return set_session_cookies(response, access, refresh)


class LogoutView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        services.logout(request.COOKIES.get(settings.REFRESH_COOKIE, ""))
        return clear_session_cookies(Response(status=status.HTTP_204_NO_CONTENT))


class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def post(self, request):
        email = str(request.data.get("email", ""))
        if email:
            services.request_password_reset(email)
        return Response({"detail": "If that email has an account, a reset link is on its way."})


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.confirm_password_reset(**serializer.validated_data)
        return Response({"detail": "Password updated. Please sign in."})


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(MeSerializer(request.user).data)

    def patch(self, request):
        serializer = MeSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class UserRoleView(APIView):
    permission_classes = [IsSuperAdmin]

    def patch(self, request, user_id):
        user = User.objects.filter(pk=user_id).first()
        if user is None:
            raise BusinessError("User not found.", code="not_found")
        serializer = RoleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.change_role(request.user, user, serializer.validated_data["role"])
        return Response(MeSerializer(user).data)
