from apps.core.exceptions import BusinessError
from apps.storage.backends import UPLOAD_URL_TTL, backend, build_key, validate_image

PUBLIC_PREFIXES = ("cars", "shop", "gallery", "tours")
PARTNER_PRIVATE_PREFIX = "partner-private"


def _check_prefix(prefix):
    if prefix.split("/")[0] not in PUBLIC_PREFIXES:
        raise BusinessError("Unknown upload folder.", code="invalid_prefix")


def presign_public_upload(prefix, content_type, size):
    _check_prefix(prefix)
    try:
        validate_image(content_type, size)
    except ValueError as exc:
        raise BusinessError(str(exc), code="invalid_image")
    key = build_key(prefix, content_type)
    return {"key": key, "upload_url": backend().presign_put(key, content_type, size),
            "expires_in": UPLOAD_URL_TTL}


def presign_private_upload(content_type, size):
    try:
        validate_image(content_type, size)
    except ValueError as exc:
        raise BusinessError(str(exc), code="invalid_image")
    key = build_key(PARTNER_PRIVATE_PREFIX, content_type)
    return {"key": key, "upload_url": backend().presign_put(key, content_type, size),
            "expires_in": UPLOAD_URL_TTL}


def confirm_upload(key):
    """The client has uploaded the file. Check that it exists and report its public URL."""
    if backend().head(key) is None:
        raise BusinessError("The upload was not found. Please try again.", code="upload_missing")
    return {"key": key, "public_url": backend().public_url(key)}


def delete_public_urls(urls):
    """Delete public uploads by their URLs. Only files in the public folders are touched."""
    deleted = 0
    for url in urls:
        key = None
        for prefix in PUBLIC_PREFIXES:
            marker = f"/{prefix}/"
            idx = url.find(marker)
            if idx != -1:
                key = url[idx + 1:].split("?", 1)[0]
                break
        if not key or key.split("/")[0] not in PUBLIC_PREFIXES:
            continue
        backend().delete(key)
        deleted += 1
    return deleted


def read_url(key):
    """A short-lived link to a private object, for partners and staff reviewing it."""
    return backend().presign_get(key)


def promote_to_public(private_key, prefix):
    """Copy a private partner photo into a public folder, then delete the private copy."""
    _check_prefix(prefix)
    filename = private_key.rsplit("/", 1)[-1]
    dst = f"{prefix.rstrip('/')}/{filename}"
    backend().copy(private_key, dst)
    backend().delete(private_key)
    return dst
