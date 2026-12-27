"""OpenAPI helpers so Swagger UI documents the cookie-based auth correctly."""

from drf_spectacular.extensions import OpenApiAuthenticationExtension


class CookieJWTAuthenticationScheme(OpenApiAuthenticationExtension):
    target_class = "apps.core.authentication.CookieJWTAuthentication"
    name = "cookieJWT"

    def get_security_definition(self, auto_schema):
        return {
            "type": "apiKey",
            "in": "cookie",
            "name": "cosmara_access",
            "description": "Set by POST /api/v1/auth/login/. For POST, PUT, PATCH and DELETE also send the "
                           "X-CSRF-Token header with the value of the cosmara_csrf cookie.",
        }


from drf_spectacular.openapi import AutoSchema  # noqa: E402
from drf_spectacular.utils import OpenApiParameter  # noqa: E402

UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}


class CsrfAwareAutoSchema(AutoSchema):
    """Adds an X-CSRF-Token header field to every write operation, so Swagger UI can send it.

    Copy the value of the cosmara_csrf cookie (readable in browser devtools after login) into the field.
    """

    def get_override_parameters(self):
        params = super().get_override_parameters()
        if self.method in UNSAFE:
            params.append(OpenApiParameter(
                name="X-CSRF-Token", location=OpenApiParameter.HEADER, required=False, type=str,
                description="Value of the cosmara_csrf cookie. Required for writes when signed in with cookies.",
            ))
        return params
