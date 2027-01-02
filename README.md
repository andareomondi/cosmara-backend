# Cosmara backend

Django REST Framework API for the Cosmara car-hire platform. It replaces Supabase: it handles
auth, the Postgres database, file storage, payments (Paystack), email, and scheduled jobs.
The full design is in `docs/backend-architecture.md`. Where that document and the code differ,
the code is the source of truth.

The Next.js frontend (`jambodrive`, branch `feat/migrate-to-django-backend`) is the only client.
It reaches this API over HTTPS. See "How the frontend uses this API" below.

## Local setup

```bash
python3.13 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # then edit .env (see the table below)
python manage.py migrate
python manage.py createsuperuser  # creates a super_admin account
python manage.py runserver        # http://localhost:8000
```

Settings read `.env` automatically (through `python-dotenv`). Real environment variables override it.

Tests use a separate database that Django creates and drops itself (`test_<DB_NAME>`):

```bash
pytest
```

Local runs and tests use in-memory file storage unless `STORAGE_BACKEND=r2` is set. Paystack calls
are faked in tests (`fake_paystack` fixture in `tests/conftest.py`).

## Environment variables

Settings are read in `config/settings.py`. Copy `.env.example` to `.env` (never commit it).

| Name | Required | Used for |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | yes | Django signing key. Use a long random value in production. |
| `DJANGO_DEBUG` | no (`0`) | Debug mode. Keep `0` in production. |
| `DJANGO_ALLOWED_HOSTS` | yes | Comma-separated hosts, e.g. `api.cosmara.co.ke`. |
| `DJANGO_SECURE_SSL_REDIRECT` | no (`true`) | Redirect HTTP to HTTPS. Set `false` for local plain-HTTP runs. |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | yes | PostgreSQL connection, read in `DATABASES` in `config/settings.py`. |
| `CORS_ALLOWED_ORIGINS` | yes | Frontend origins allowed to call the API with cookies. |
| `COOKIE_DOMAIN` | yes | Cookie domain, e.g. `.cosmara.co.ke`, so sessions work on every subdomain. |
| `FRONTEND_URL` | yes | Public site URL. Used for links in emails and Paystack return URLs. |
| `API_PUBLIC_URL` | yes | Public API URL. Used for the Paystack callback and webhook. |
| `API_DOCS_PUBLIC` | no (`false`) | Opens Swagger and ReDoc to everyone. Keep `false` in production. |
| `GOOGLE_CLIENT_ID` | for Google sign-in | Must match the frontend's `NEXT_PUBLIC_GOOGLE_CLIENT_ID`. |
| `TURNSTILE_SECRET_KEY` | for bot checks | Cloudflare Turnstile. Checks are skipped when unset (local only). |
| `PAYSTACK_SECRET_KEY` | yes for payments | Paystack API calls and webhook signature checks. |
| `RESEND_API_KEY`, `RESEND_FROM_EMAIL` | yes for email | Resend sender. The outbox job sends through it. |
| `TEAM_INBOX` | yes | Address that receives team alerts (new bookings, contact messages). |
| `STORAGE_BACKEND` | no (`memory`) | `r2` in production. |
| `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET` | when `r2` | Cloudflare R2 credentials and bucket (`cosmara-media`). |
| `R2_PUBLIC_BASE_URL` | when `r2` | Public image domain, e.g. `https://images.cosmara.co.ke`. |
| `SENTRY_DSN` | no | Error reporting. |
| `LOG_LEVEL` | no (`INFO`) | Log verbosity. |

Migration-only variables (for the Supabase data import in `migration/`, not needed by the running
API): `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`. Keep them out of `.env` on the server after the import.

## How the frontend uses this API

- **Base URL.** Every route is under `/api/v1/`. The frontend's `NEXT_PUBLIC_API_URL` is the host
  only (for example `https://api.cosmara.co.ke`).
- **Two clients.** Server code (server components and server actions) uses `apiFetch` in
  `lib/api/client.ts`. It forwards the visitor's cookies, so the backend sees the same session.
  Browser code uses `apiRequest` in `lib/api/browser.ts` with `credentials: include`.
- **Sessions.** Login sets two HttpOnly cookies: `cosmara_access` (15 minutes) and `cosmara_refresh`
  (30 days, rotated and blacklisted on use). The frontend proxy refreshes the access cookie
  transparently. Nothing in the browser can read these cookies.
- **CSRF.** Unsafe methods (POST, PUT, PATCH, DELETE) must send the `cosmara_csrf` cookie's value
  in the `X-CSRF-Token` header. Both clients do this automatically.
- **Errors.** Every error has one shape: `{"error": {"code", "message", "fields"}}`. The frontend's
  `ApiError` exposes `status`, `code` and `message`. Form errors use `fields`.
- **Roles.** `customer`, `facilitator` and `super_admin`. Staff routes (`/api/v1/staff/...`) need
  `facilitator` or `super_admin`. Some are super-admin only (fleet edits, role changes, admin bookings).
- **Payments.** The frontend never talks to Paystack directly. It starts a checkout with a per-kind
  pay route (for example `POST /api/v1/bookings/<id>/pay/`), then polls
  `GET /api/v1/payments/<kind>/<id>/status/`. The backend's webhook is the source of truth:
  it confirms bookings and records every payment, even if the customer closed the browser.
- **Uploads.** Images go straight from the browser to R2. The frontend asks for a presigned URL
  (`/api/v1/storage/presign/`), PUTs the file, then confirms (`/api/v1/storage/confirm/`).

## API documentation and testing

- Swagger UI: `/api/docs/` (try any endpoint)
- ReDoc: `/api/redoc/`
- OpenAPI schema: `/api/schema/`

These are restricted to super admins unless `API_DOCS_PUBLIC=true`.

To try authenticated endpoints in Swagger UI: call `POST /api/v1/auth/login/`, then copy the value of
the `cosmara_csrf` cookie into the `X-CSRF-Token` field on write operations. The browser sends the
other cookies automatically.

Paystack's callback and webhook endpoints are hidden from the docs, because only Paystack calls them.

## Feature map

| Area | Public | Signed in | Staff (`/api/v1/staff/...`) |
| --- | --- | --- | --- |
| Auth | signup, verify, login, Google, refresh, password reset | logout, `me` | user list, change role (super admin) |
| Cars | browse, detail | | create, edit, delete, availability (super admin) |
| Bookings | | create, mine, detail, pay, cancel, restore | list, detail, status, admin create (pending until paid), return, return fee charge |
| Payments | | status, resend | Paystack callback and webhook (server-side only) |
| Reviews | recent, per car | submit, reviewable bookings | pending list, moderate |
| Airport | rates | request, mine, pay | list, status, rates |
| Weddings | submit enquiry | mine, pay | list, detail, contacted, quote, close, notes |
| Tours | list | request, my requests, pay | tours, requests, details, status |
| Shop | products, settings | place order, orders, pay, return | products, settings, orders, steps, returns |
| Partners | | application, cars, photos, submit, bookings | applications, approve, reject |
| Gallery | list | | create, edit, delete |
| Support | contact form | | messages |
| Storage | | presign, confirm | presign, confirm, delete (public folders) |

## Modules and how they interact

Each app in `apps/` owns its models, services, serializers and views. Views are thin: business
rules live in `services.py`.

| Module | What it owns | Talks to |
| --- | --- | --- |
| `core` | Audit log (`record()`), error format, permission classes, cookie auth, staff URL map | Used by every app |
| `accounts` | Users, roles, sessions, email verification, password reset, Google and Turnstile checks, the Supabase password hasher | `notifications` (verification and reset emails) |
| `cars` | Fleet, availability flag, daily price, partner ownership | `bookings` (availability), `partners` (approved submissions create cars), `storage` (photos) |
| `bookings` | Car bookings: pricing, overlap checks, status rules, late-return fees, cancel and restore | `cars`, `payments` (pay route and confirmation), `notifications` (every status change) |
| `payments` | One `Payment` row per checkout for any kind (booking, airport, wedding, tour, shop, facilitator fee). Paystack initiate, verify, webhook | `bookings`, `airport`, `weddings`, `tours`, `shop` through adapters in `apps/payments/adapters.py` |
| `reviews` | Customer reviews, moderation | `bookings` (only completed bookings can be reviewed), `notifications` |
| `airport` | Airport pickup rates and requests | `payments`, `notifications`, scheduled job `close_past_airport_pickups` |
| `weddings` | Wedding enquiries, quotes, payment | `payments`, `notifications` |
| `tours` | Tour catalogue and tour requests | `payments`, `notifications` |
| `shop` | Products, options, delivery settings, orders, returns, order event log | `payments`, `notifications` |
| `partners` | Partner applications (multi-step), partner car submissions, approval (creates a car), partner bookings view | `cars`, `storage` (private photos), `notifications` |
| `gallery` | Event gallery entries | `storage` (public `gallery/` folder) |
| `support` | Contact messages from the public form | `notifications` (team inbox) |
| `notifications` | Email outbox and team alerts. Every email is written here first, then sent | Resend (via `send_pending_emails`) |
| `storage` | Presigned upload and read URLs for R2. Public folders are `cars`, `shop`, `gallery`, `tours`. Partner photos are private | `cars`, `partners`, `shop`, `gallery`, `tours` |

### Email and side effects

- The backend sends every customer and partner email through `notifications`. It writes to the outbox
  first, so a failed send is retried by the `send_pending_emails` job.
- Booking emails: received (`booking-created`), confirmed and receipt (on payment), status changes,
  payment failed, return, cancel and restore.
- The role-change email is the one exception: the frontend sends it, because the backend does not.
- Partner emails (application received, approved, rejected) come from `partners`.

### Scheduled jobs

Run as systemd timers (see `deploy/`):

| Command | Interval | Purpose |
| --- | --- | --- |
| `expire_unpaid_bookings` | every 5 min | Marks pay-now bookings that were never paid as `failed` |
| `close_past_airport_pickups` | every 30 min | Closes or expires airport pickups whose arrival time has passed |
| `send_pending_emails` | every 1 min | Sends queued emails through Resend, with retries |

## Layout

- `config/`: settings, root URLs (`api_urls.py` maps every app under `/api/v1/`).
- `apps/`: one folder per module (see the table above).
- `apps/core/staff_urls.py`: all staff routes under `/api/v1/staff/`.
- `docs/`: architecture design.
- `migration/`: the one-off Supabase data import (see `migration/README.md`).
- `deploy/`: systemd units and nginx config.

## Importing data from Supabase

See `migration/README.md`. It loads the Supabase tables and storage metadata into the target database,
maps them onto the Django tables (including bcrypt password hashes), and copies every image to R2
under the same key. The import is safe to re-run.

## Deploying

1. Create user `cosmara`, clone to `/srv/cosmara-backend`, create `.venv`, install `requirements.txt`, write `.env`.
2. `python manage.py migrate`
3. Run the data import if this is the first deployment (see `migration/README.md`).
4. Copy `deploy/*.service`, `deploy/*.timer` to `/etc/systemd/system/`, then `systemctl enable --now cosmara-api.service` and the three timers.
5. Install `deploy/nginx-api.conf` for `api.cosmara.co.ke` and get a certificate with certbot.
6. Set the Paystack dashboard callback and webhook URLs to `https://api.cosmara.co.ke/api/v1/payments/paystack/...`.
7. Configure an R2 CORS rule that allows PUT from the frontend origin, so partner photo uploads work.

## Checks

```bash
ruff check .
pytest
python manage.py check
```
