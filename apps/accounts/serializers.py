from rest_framework import serializers

from apps.accounts.models import User


class SignupSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8, max_length=128)
    full_name = serializers.CharField(max_length=160, required=False, allow_blank=True, default="")
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, max_length=128)


class TokenSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=200)


class PasswordResetConfirmSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=200)
    password = serializers.CharField(write_only=True, min_length=8, max_length=128)


class GoogleSerializer(serializers.Serializer):
    id_token = serializers.CharField(max_length=4096)


class RoleSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=[c[0] for c in User.ROLE_CHOICES])


class MeSerializer(serializers.ModelSerializer):
    is_partner = serializers.SerializerMethodField()
    email_verified = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "phone", "profile_image", "role", "total_bookings",
                  "join_date", "email_verified", "is_partner"]
        read_only_fields = ["id", "email", "role", "total_bookings", "join_date", "email_verified", "is_partner"]

    def get_is_partner(self, user):
        return user.cars.exists() or user.partner_applications.filter(status="approved").exists()

    def get_email_verified(self, user):
        return user.email_verified_at is not None
