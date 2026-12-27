# Cosmara backend

Django REST Framework API for the Cosmara car-hire platform. Replaces Supabase (auth, Postgres, storage, RLS, RPC, pg_cron). The full design is in `docs/backend-architecture.md`.

## Local setup

```bash
python3.13 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env   # then fill in the values
createdb cosmara_dev
export DATABASE_URL=postgres://postgres:postgres@localhost:5432/cosmara_dev
python manage.py migrate
python manage.py runserver
```

Tests use `cosmara_test` (`DATABASE_URL=postgres://postgres:postgres@localhost:5432/cosmara_test pytest`). Local runs use the in-memory storage backend unless `STORAGE_BACKEND=r2` is set.

## API documentation and testing

- Swagger UI: `/api/docs/` (interactive, try any endpoint)
- ReDoc: `/api/redoc/`
- OpenAPI schema: `/api/schema/`

The docs are restricted to super admins, because they expose every route. Set `API_DOCS_PUBLIC=true` to open them to everyone (not recommended in production).

To try authenticated endpoints in Swagger UI: call `POST /api/v1/auth/login/`, then copy the value of the `cosmara_csrf` cookie into the `X-CSRF-Token` field on write operations. Browsers send the other cookies automatically.

Paystack's callback and webhook endpoints are omitted from the docs because only Paystack calls them.

## Feature map

| Area | Public | Signed in | Staff (`/api/v1/staff/...`) |
| --- | --- | --- | --- |
| Auth | signup, verify, login, Google, refresh, password reset | logout, `me` | user list, change role (super admin) |
| Cars | browse, detail, availability | | create, edit, delete, availability (super admin) |
| Bookings | | create, mine, detail, pay, cancel, restore | list, detail, status, admin create, return, return fee charge |
| Payments | | status, resend | Paystack callback and webhook (server-side) |
| Reviews | recent, per car | submit, reviewable bookings | pending list, moderate |
| Airport | rates | request, mine, pay | list, status, rates |
| Weddings | submit enquiry | mine, cancel, pay | list, detail, contacted, quote, close, notes |
| Tours | list | request, my requests, pay | tours, requests, details, status |
| Shop | products, cart lines | place order, orders, pay, return | products, settings, orders, steps, returns |
| Partners | | application, cars, photos, submit, bookings | applications, approve, reject |
| Gallery | list | | create, edit, delete |
| Support | contact form (public) | | messages |

## Layout

- `config/`: settings, root URLs (`api_urls.py` maps every app under `/api/v1/`).
- `apps/core`: audit log, errors (`{"error": {"code", "message", "fields"}}`), permissions, cookie auth.
- `apps/accounts`, `cars`, `bookings`, `payments`, `reviews`, `airport`, `weddings`, `tours`, `shop`, `partners`, `gallery`, `support`, `notifications`, `storage`.
- Staff routes live under `/api/v1/staff/`, aggregated in `apps/core/staff_urls.py`.

## Scheduled jobs

Run as systemd timers (see `deploy/`):

| Command | Interval |
| --- | --- |
| `expire_unpaid_bookings` | every 5 min |
| `close_past_airport_pickups` | every 30 min |
| `send_pending_emails` | every 1 min |

## Deploying

1. Create user `cosmara`, clone to `/srv/cosmara-backend`, create `.venv`, install `requirements.txt`, write `.env`.
2. `python manage.py migrate`
3. Copy `deploy/*.service`, `deploy/*.timer` to `/etc/systemd/system/`, then `systemctl enable --now cosmara-api.service` and the three timers.
4. Install `deploy/nginx-api.conf` for `api.cosmara.co.ke` and get a certificate with certbot.

## Checks

```bash
ruff check .
pytest
python manage.py check
```
