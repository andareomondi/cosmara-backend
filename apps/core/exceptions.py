from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.views import exception_handler as drf_exception_handler


class BusinessError(APIException):
    """A rule the business enforces: an invalid transition, a car already booked, a payment limit."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "This action is not allowed right now."
    default_code = "business_rule"

    def __init__(self, message=None, code=None, fields=None):
        super().__init__(detail=message or self.default_detail, code=code or self.default_code)
        self.fields = fields or {}


def exception_handler(exc, context):
    """Every error response has one shape: {"error": {"code", "message", "fields"}}."""
    response = drf_exception_handler(exc, context)
    if response is None:
        return None

    data = response.data
    fields = {}
    if isinstance(data, dict) and "detail" not in data:
        fields = data
        message = "Please correct the highlighted fields."
        code = "validation_error"
    else:
        detail = data.get("detail", "Request failed.") if isinstance(data, dict) else "Request failed."
        message = str(detail)
        raised = exc.get_codes() if isinstance(getattr(exc, "detail", None), str) else None
        code = str(raised or getattr(exc, "default_code", None) or "error")
        if isinstance(exc, BusinessError):
            fields = exc.fields
    response.data = {"error": {"code": code, "message": message, "fields": fields}}
    return response
