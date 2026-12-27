import re

KE_MOBILE = re.compile(r"^(?:\+?254|0)?([17]\d{8})$")


def normalize_ke_phone(raw):
    """Return the 254XXXXXXXXX form M-Pesa expects, or raise ValueError."""
    digits = re.sub(r"[\s\-()]", "", str(raw or ""))
    match = KE_MOBILE.match(digits)
    if not match:
        raise ValueError("Enter a valid Kenyan mobile number, for example 0712345678.")
    return f"254{match.group(1)}"
