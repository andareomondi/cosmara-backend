"""Object storage. R2 in production (S3-compatible API), an in-memory fake for tests and local runs."""

import uuid
from functools import lru_cache

from django.conf import settings

ALLOWED_IMAGE_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024
UPLOAD_URL_TTL = 300
READ_URL_TTL = 900


class R2Backend:
    def __init__(self, cfg):
        import boto3

        self.cfg = cfg
        self.client = boto3.client(
            "s3",
            endpoint_url=f"https://{cfg['ACCOUNT_ID']}.r2.cloudflarestorage.com",
            aws_access_key_id=cfg["ACCESS_KEY_ID"],
            aws_secret_access_key=cfg["SECRET_ACCESS_KEY"],
            region_name="auto",
        )

    def presign_put(self, key, content_type, size):
        return self.client.generate_presigned_url(
            "put_object",
            Params={"Bucket": self.cfg["BUCKET"], "Key": key, "ContentType": content_type,
                    "ContentLength": size},
            ExpiresIn=UPLOAD_URL_TTL,
        )

    def presign_get(self, key, ttl=READ_URL_TTL):
        return self.client.generate_presigned_url(
            "get_object", Params={"Bucket": self.cfg["BUCKET"], "Key": key}, ExpiresIn=ttl,
        )

    def head(self, key):
        from botocore.exceptions import ClientError

        try:
            meta = self.client.head_object(Bucket=self.cfg["BUCKET"], Key=key)
        except ClientError:
            return None
        return {"size": meta["ContentLength"], "content_type": meta.get("ContentType", "")}

    def copy(self, src, dst):
        self.client.copy_object(
            Bucket=self.cfg["BUCKET"], Key=dst,
            CopySource={"Bucket": self.cfg["BUCKET"], "Key": src},
        )

    def delete(self, key):
        self.client.delete_object(Bucket=self.cfg["BUCKET"], Key=key)

    def public_url(self, key):
        return f"{self.cfg['PUBLIC_BASE_URL'].rstrip('/')}/{key}"


class MemoryBackend:
    def __init__(self, cfg=None):
        self.objects = {}

    def presign_put(self, key, content_type, size):
        return f"memory://upload/{key}"

    def upload(self, key, content_type, size):
        """Test helper: pretend the client uploaded the file."""
        self.objects[key] = {"size": size, "content_type": content_type}

    def presign_get(self, key, ttl=READ_URL_TTL):
        return f"memory://read/{key}"

    def head(self, key):
        return self.objects.get(key)

    def copy(self, src, dst):
        self.objects[dst] = dict(self.objects[src])

    def delete(self, key):
        self.objects.pop(key, None)

    def public_url(self, key):
        return f"memory://public/{key}"


@lru_cache(maxsize=1)
def backend():
    if settings.STORAGE_BACKEND == "r2":
        return R2Backend(settings.R2)
    return MemoryBackend()


def build_key(prefix, content_type):
    ext = ALLOWED_IMAGE_TYPES[content_type]
    return f"{prefix.rstrip('/')}/{uuid.uuid4().hex}.{ext}"


def validate_image(content_type, size):
    """Raise ValueError with a readable message if the file is not an allowed image."""
    if content_type not in ALLOWED_IMAGE_TYPES:
        raise ValueError("Upload a JPEG, PNG or WebP image.")
    if not size or size > MAX_IMAGE_BYTES:
        raise ValueError("Each photo must be 5 MB or smaller.")
