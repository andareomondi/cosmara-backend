from django.conf import settings
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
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
from apps.core.audit import record
from apps.core.exceptions import BusinessError
from apps.core.permissions import IsSuperAdmin
from apps.support import services as support_services

GENERIC_SIGNUP = {"detail": "Check your email to finish creating your account."}


def set_session_cookies(response, access, refresh):
    secure = settings.AUTH_COOKIE_SECURE
    domain = settings.AUTH_COOKIE_DOMAIN
    response.set_cookie(settings.ACCESS_COOKIE, access, max_age=15 * 60, httponly=True,
                        secure=secure, samesite="Lax", domain=domain, path="/")
    response.set_cookie(settings.REFRESH_COOKIE, refresh, max_age=30 * 24 * 3600, httponly=True,
                        secure=secure, samesite="Lax", domain=domain, path="/")
    response.set_cookie(settings.CSRF_COOKIE, _new_csrf(), max_age=30 * 24 * 3600, httponly=False,
                        secure=secure, samesite="Lax", domain=domain, path="/")
    return response


def clear_session_cookies(response):
    domain = settings.AUTH_COOKIE_DOMAIN
    response.delete_cookie(settings.ACCESS_COOKIE, domain=domain, path="/")
    response.delete_cookie(settings.REFRESH_COOKIE, domain=domain, path="/")
    response.delete_cookie(settings.CSRF_COOKIE, domain=domain, path="/")
    return response


def _new_csrf():
    import secrets

    return secrets.token_urlsafe(24)


class SignupView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    @extend_schema(request=SignupSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        serializer = SignupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        support_services.verify_turnstile(request.data.get("captcha_token", ""), request.META.get("REMOTE_ADDR"))
        services.signup(**serializer.validated_data)
        return Response(GENERIC_SIGNUP, status=status.HTTP_202_ACCEPTED)


class VerifyEmailView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        serializer = TokenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.verify_email(serializer.validated_data["token"])
        return Response({"detail": "Email verified."})


class ResendVerificationView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        support_services.verify_turnstile(request.data.get("captcha_token", ""), request.META.get("REMOTE_ADDR"))
        email = str(request.data.get("email", ""))
        if email:
            services.resend_verification(email)
        return Response({"detail": "If that account is waiting for verification, a new link is on its way."})


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    @extend_schema(request=LoginSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        support_services.verify_turnstile(request.data.get("captcha_token", ""), request.META.get("REMOTE_ADDR"))
        user = services.authenticate(**serializer.validated_data)
        if user is None:
            raise BusinessError("Email or password is incorrect.", code="invalid_credentials")
        if user.email_verified_at is None:
            raise BusinessError("Please verify your email before signing in.", code="email_not_verified")
        access, refresh = services.issue_session(user)
        response = Response(MeSerializer(user).data)
        return set_session_cookies(response, access, refresh)


class GoogleLoginView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    @extend_schema(request=GoogleSerializer, responses=OpenApiTypes.OBJECT)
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

    @extend_schema(request=None, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        raw = request.COOKIES.get(settings.REFRESH_COOKIE, "")
        if not raw:
            raise BusinessError("Your session has ended. Please sign in again.", code="session_ended")
        user, (access, refresh) = services.refresh_session(raw)
        response = Response(MeSerializer(user).data)
        return set_session_cookies(response, access, refresh)


class LogoutView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=None, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        services.logout(request.COOKIES.get(settings.REFRESH_COOKIE, ""))
        return clear_session_cookies(Response(status=status.HTTP_204_NO_CONTENT))


class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        support_services.verify_turnstile(request.data.get("captcha_token", ""), request.META.get("REMOTE_ADDR"))
        email = str(request.data.get("email", ""))
        if email:
            services.request_password_reset(email)
        return Response({"detail": "If that email has an account, a reset link is on its way."})


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    @extend_schema(request=PasswordResetConfirmSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.confirm_password_reset(**serializer.validated_data)
        return Response({"detail": "Password updated. Please sign in."})


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=MeSerializer)
    def get(self, request):
        return Response(MeSerializer(request.user).data)

    @extend_schema(request=MeSerializer, responses=MeSerializer)
    def patch(self, request):
        serializer = MeSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        record("user.profile_updated", "user", request.user.pk, actor=request.user,
               fields=sorted(serializer.validated_data))
        return Response(serializer.data)


class UserRoleView(APIView):
    permission_classes = [IsSuperAdmin]

    @extend_schema(request=RoleSerializer, responses=MeSerializer)
    def patch(self, request, user_id):
        user = User.objects.filter(pk=user_id).first()
        if user is None:
            raise BusinessError("User not found.", code="not_found")
        serializer = RoleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.change_role(request.user, user, serializer.validated_data["role"])
        return Response(MeSerializer(user).data)


class StaffUserListView(generics.ListAPIView):
    """Every account, newest first. Super admins only. Filter with ?q= (name or email) or ?role=."""

    permission_classes = [IsSuperAdmin]
    serializer_class = MeSerializer

    def get_queryset(self):
        from django.db.models import Q

        qs = User.objects.all()
        if q := self.request.query_params.get("q"):
            qs = qs.filter(Q(email__icontains=q) | Q(full_name__icontains=q))
        if role := self.request.query_params.get("role"):
            qs = qs.filter(role=role)
        return qs
