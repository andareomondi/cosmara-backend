# Known issues (backend)

Re-check with `manage.py check --deploy`, `pytest`, and `ruff check .`.

## Fixed

- Django admin was open to any staff flag and any staff user could change roles. Admin now requires `super_admin`; only superusers can change access fields.
- Contact messages were readable by facilitators. Now super-admin only, as under Supabase.
- `GET /staff/shop/products/<id>/` returned 500. Fixed.
- Duplicate `/api/v1/me/` route removed; the frontend uses `/auth/me/`.
- Permission matrix test added: every endpoint is checked against a written policy, and new staff views must be classified.
- List endpoints wrapped results in pagination objects the frontend cannot read. The global paginator is now off; views opt in.
- Models were not registered in the admin. Every app now has `admin.py`; `tests/test_admin.py` fails if any model is missing.
- Audit log existed but was editable, not shown in the admin, and missing on several writes. Rows are now append-only, visible read-only, and written for car deletes and availability, shop product and settings changes, wedding notes, and profile updates.
- Django's own admin change history (`LogEntry`) is now visible read-only.

## Open

- **drf-spectacular warnings (about 30):** duplicate serializer names (`_Serializer`, `StaffTourRequest`, `_Request`), operationId collisions on staff shop product routes, enum name collisions (`status`, `payment_status`, `fuel`, `transmission`), and untyped `SerializerMethodField`s. Swagger output is less accurate until these are fixed. Fix with explicit serializer names, `ENUM_NAME_OVERRIDES`, and `@extend_schema_field`.
- **HSTS subdomains and preload:** off by default. Enable with `DJANGO_HSTS_INCLUDE_SUBDOMAINS=true` and `DJANGO_HSTS_PRELOAD=true` once every subdomain serves HTTPS.
- **Audit coverage gaps still open:** support request creation, notification sends, and storage deletes are not audited. Payment webhooks are recorded in `PaymentEvent` instead.
- **Formatting:** `ruff format --check` reports 90 files that differ. Lint passes; formatting is not enforced yet.
- **Admin access:** any staff user can open the admin. Consider restricting it to `super_admin` role via a custom admin permission.
