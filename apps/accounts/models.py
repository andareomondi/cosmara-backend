from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models

from apps.core.models import TimeStampedModel


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra):
        if not email:
            raise ValueError("An email address is required.")
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault("role", "super_admin")
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        return self.create_user(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin, TimeStampedModel):
    """One row per person. Replaces auth.users plus public.profiles from Supabase."""

    ROLE_CHOICES = [
        ("customer", "Customer"),
        ("facilitator", "Facilitator"),
        ("super_admin", "Super admin"),
    ]

    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=160, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    profile_image = models.URLField(blank=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="customer")
    total_bookings = models.PositiveIntegerField(default=0)
    join_date = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    email_verified_at = models.DateTimeField(null=True, blank=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        ordering = ["-join_date"]

    def __str__(self):
        return self.email


class SocialIdentity(TimeStampedModel):
    """Links a Google account to a user. One Google account maps to exactly one user."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="social_identities")
    provider = models.CharField(max_length=20, choices=[("google", "Google")])
    provider_uid = models.CharField(max_length=255)
    email_at_link = models.EmailField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["provider", "provider_uid"], name="unique_social_identity"),
        ]


class OneTimeToken(TimeStampedModel):
    """Email verification and password reset tokens. Only a hash is stored; tokens are single-use."""

    PURPOSES = [("verify_email", "Verify email"), ("reset_password", "Reset password")]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="one_time_tokens")
    purpose = models.CharField(max_length=20, choices=PURPOSES)
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
