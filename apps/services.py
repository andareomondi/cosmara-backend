from apps.storage.backends import backend, build_key, validate_image

PUBLIC_PREFIXES = {
    "cars": "cars",
    "shop": "shop",
    "gallery": "gallery",
    "tours": "tours",
}


def presign_public_upload(purpose, content_type, size):
    """Staff catalogue uploads. Returns the object key and a short-lived URL the browser PUTs to."""
    if purpose not in PUBLIC_PREFIXES:
        raise ValueError("Unknown upload purpose.")
    validate_image(content_type, size)
    key = build_key(f"{PUBLIC_PREFIXES[purpose]}/uploads", content_type)
    return {"key": key, "upload_url": backend().presign_put(key, content_type, size),
            "public_url": backend().public_url(key)}


def confirm_upload(key, content_type, size):
    """After the browser uploads, check the object really exists and matches what was declared."""
    meta = backend().head(key)
    if meta is None:
        raise ValueError("The upload was not found. Try again.")
    if meta["size"] > 5 * 1024 * 1024 or meta["content_type"] != content_type:
        raise ValueError("The uploaded file does not match what was requested.")
    return backend().public_url(key)
