"""Copy every Supabase Storage object into the R2 bucket, using the same key.

Run from the backend folder, after 01_staging_public.sql has been loaded on the target DB:

    cd /srv/cosmara-backend
    export DATABASE_URL=postgres://...            # target database
    export SUPABASE_URL=https://axpglbklaqelbbkbynul.supabase.co
    export SUPABASE_SERVICE_ROLE_KEY=...          # from the Supabase dashboard; never commit it
    export DJANGO_SETTINGS_MODULE=config.settings
    export STORAGE_BACKEND=r2 R2_ACCOUNT_ID=... R2_ACCESS_KEY_ID=... R2_SECRET_ACCESS_KEY=...
    .venv/bin/python migration/supabase-export/03_copy_images.py

Safe to re-run: objects already in R2 are skipped. Prints a summary and exits non-zero if any copy failed.
"""
import os
import sys

import django
import boto3
import requests
from django.db import connection

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
sys.path.insert(0, os.getcwd())
django.setup()
from django.conf import settings  # noqa: E402

SUPABASE_URL = os.environ["SUPABASE_URL"].rstrip("/")
SERVICE_KEY = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
r2 = settings.R2
s3 = boto3.client(
    "s3",
    endpoint_url=f"https://{r2['ACCOUNT_ID']}.r2.cloudflarestorage.com",
    aws_access_key_id=r2["ACCESS_KEY_ID"],
    aws_secret_access_key=r2["SECRET_ACCESS_KEY"],
    region_name="auto",
)

with connection.cursor() as cur:
    cur.execute(
        "SELECT data->>'bucket_id', data->>'name', COALESCE(data->'metadata'->>'mimetype', 'application/octet-stream') "
        "FROM supabase_legacy.rows WHERE tbl = 'storage.objects' ORDER BY 1, 2"
    )
    objects = cur.fetchall()

copied = skipped = failed = 0
for bucket, name, mimetype in objects:
    try:
        s3.head_object(Bucket=r2["BUCKET"], Key=name)
        skipped += 1
        continue
    except s3.exceptions.ClientError:
        pass
    url = f"{SUPABASE_URL}/storage/v1/object/{bucket}/{name}"
    res = requests.get(url, headers={"Authorization": f"Bearer {SERVICE_KEY}"}, timeout=60)
    if res.status_code != 200:
        failed += 1
        print(f"FAILED {bucket}/{name}: HTTP {res.status_code}")
        continue
    s3.put_object(Bucket=r2["BUCKET"], Key=name, Body=res.content, ContentType=mimetype,
                  CacheControl="public, max-age=31536000, immutable")
    copied += 1

print(f"objects={len(objects)} copied={copied} already_present={skipped} failed={failed}")
sys.exit(1 if failed else 0)
