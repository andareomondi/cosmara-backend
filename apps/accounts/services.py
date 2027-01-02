import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import OneTimeToken, SocialIdentity, User
from apps.core.audit import record
from apps.core.exceptions import BusinessError
from apps.notifications.services import queue_email

VERIFY_TTL = timedelta(hours=24)
RESET_TTL = timedelta(hours=1)
RESET_COOLDOWN = timedelta(seconds=60)   # minimum wait between reset emails for one account
GOOGLE_ISSUERS = {"accounts.google.com", "https://accounts.google.com"}


def _hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _issue_one_time_token(user, purpose, ttl):
    raw = secrets.token_urlsafe(32)
    OneTimeToken.objects.create(
        user=user, purpose=purpose, token_hash=_hash(raw), expires_at=timezone.now() + ttl
    )
    return raw


def _consume_one_time_token(raw, purpose):
    token = (
        OneTimeToken.objects.select_for_update()
        .select_related("user")
        .filter(token_hash=_hash(raw), purpose=purpose, used_at__isnull=True)
        .first()
    )
    if token is None or token.expires_at < timezone.now():
        raise BusinessError("This link is invalid or has expired.", code="invalid_token")
    token.used_at = timezone.now()
    token.save(update_fields=["used_at", "updated_at"])
    return token.user


def send_verification_email(user):
    raw = _issue_one_time_token(user, "verify_email", VERIFY_TTL)
    link = f"{settings.FRONTEND_URL}/auth/verify?token={raw}"
    queue_email(
        f"user:{user.id}:verify:{timezone.now().date()}", user.email, "Verify your Cosmara account",
        "Verify your email", [("Link", link)],
        intro="Confirm your email address to finish setting up your Cosmara account. The link expires in 24 hours.",
    )


def signup(email, password, full_name="", phone=""):
    """Create an account. Returns the user, or None if the email is taken.

    The API answers the same way either way, so the response never reveals which emails exist.
    """
    email = email.strip().lower()
    if User.objects.filter(email=email).exists():
        return None
    user = User(email=email, full_name=full_name, phone=phone)
    try:
        validate_password(password, user)
    except DjangoValidationError as exc:
        raise BusinessError(" ".join(exc.messages), code="weak_password", fields={"password": exc.messages})
    user.set_password(password)
    with transaction.atomic():
        user.save()
        send_verification_email(user)
    return user


def verify_email(raw_token):
    with transaction.atomic():
        user = _consume_one_time_token(raw_token, "verify_email")
        if user.email_verified_at is None:
            user.email_verified_at = timezone.now()
            user.save(update_fields=["email_verified_at", "updated_at"])
    return user


def authenticate(email, password):
    user = User.objects.filter(email=email.strip().lower()).first()
    if user is None or not user.is_active:
        return None
    # check_password also upgrades imported Supabase bcrypt hashes to the default hasher.
    return user if user.check_password(password) else None


def issue_session(user):
    refresh = RefreshToken.for_user(user)
    return str(refresh.access_token), str(refresh)


def refresh_session(raw_refresh):
    try:
        old = RefreshToken(raw_refresh)
    except Exception:  # noqa: BLE001  any invalid, expired or revoked token is the same to us
        raise BusinessError("Your session has ended. Please sign in again.", code="session_ended")
    user = User.objects.filter(pk=old["user_id"], is_active=True).first()
    if user is None:
        raise BusinessError("Your session has ended. Please sign in again.", code="session_ended")
    old.blacklist()
    return user, issue_session(user)


def logout(raw_refresh):
    if not raw_refresh:
        return
    try:
        RefreshToken(raw_refresh).blacklist()
    except Exception:  # noqa: BLE001  logging out must always succeed
        return


def request_password_reset(email):
    # Only verified accounts can reset by email. This stops reset emails going to addresses
    # that were typed in but never confirmed, and keeps bounces and spam complaints down.
    user = User.objects.filter(
        email=email.strip().lower(), is_active=True, email_verified_at__isnull=False,
    ).first()
    if user is None:
        return
    # Within the cooldown the request is accepted silently: no email, same response as always.
    if OneTimeToken.objects.filter(
        user=user, purpose="reset_password", created_at__gt=timezone.now() - RESET_COOLDOWN,
    ).exists():
        return
    raw = _issue_one_time_token(user, "reset_password", RESET_TTL)
    link = f"{settings.FRONTEND_URL}/auth/reset?token={raw}"
    queue_email(
        f"user:{user.id}:reset:{secrets.token_hex(8)}", user.email, "Reset your Cosmara password",
        "Reset your password", [("Link", link)],
        intro="Use this link to choose a new password. It expires in one hour. If you did not ask for this, ignore this email.",
    )


def confirm_password_reset(raw_token, new_password):
    with transaction.atomic():
        user = _consume_one_time_token(raw_token, "reset_password")
        try:
            validate_password(new_password, user)
        except DjangoValidationError as exc:
            raise BusinessError(" ".join(exc.messages), code="weak_password", fields={"password": exc.messages})
        user.set_password(new_password)
        user.save(update_fields=["password", "updated_at"])
        revoke_all_sessions(user)
        record("account.password_reset", "user", user.id, actor=user)
    return user


def revoke_all_sessions(user):
    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)


def sign_in_with_google(raw_id_token):
    if not settings.GOOGLE_CLIENT_ID:
        raise BusinessError("Google sign-in is not configured.", code="not_configured")
    try:
        claims = google_id_token.verify_oauth2_token(
            raw_id_token, google_requests.Request(), settings.GOOGLE_CLIENT_ID
        )
    except ValueError:
        raise BusinessError("Google sign-in could not be verified.", code="invalid_google_token")
    if claims.get("iss") not in GOOGLE_ISSUERS or not claims.get("email_verified"):
        raise BusinessError("Google sign-in could not be verified.", code="invalid_google_token")

    uid = claims["sub"]
    email = claims["email"].lower()
    with transaction.atomic():
        link = SocialIdentity.objects.select_related("user").filter(provider="google", provider_uid=uid).first()
        if link:
            user = link.user
        else:
            # Only link to an existing account when Google has verified the email address.
            user = User.objects.filter(email=email).first()
            if user is None:
                user = User(email=email, full_name=claims.get("name", ""))
                user.set_unusable_password()
                user.email_verified_at = timezone.now()
                user.save()
                record("account.created", "user", user.id, actor=None, method="google")
            SocialIdentity.objects.create(user=user, provider="google", provider_uid=uid, email_at_link=email)
        if user.email_verified_at is None:
            user.email_verified_at = timezone.now()
            user.save(update_fields=["email_verified_at", "updated_at"])
    if not user.is_active:
        raise BusinessError("This account is disabled.", code="account_disabled")
    return user


def change_role(actor, user, role):
    if role not in dict(User.ROLE_CHOICES):
        raise BusinessError("Unknown role.", code="invalid_role", fields={"role": ["Unknown role."]})
    with transaction.atomic():
        previous = user.role
        user.role = role
        user.save(update_fields=["role", "updated_at"])
        record("user.role_changed", "user", user.id, actor=actor, previous=previous, role=role)
    return user


def resend_verification(email):
    """Send a fresh verification link to an unverified account. Silent for unknown or verified emails."""
    user = User.objects.filter(email=email.strip().lower(), is_active=True).first()
    if user is not None and user.email_verified_at is None:
        send_verification_email(user)
