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
