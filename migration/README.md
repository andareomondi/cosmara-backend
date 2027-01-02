# Supabase to Django data import

Moves the live Supabase data (Postgres tables, auth logins and storage files) into the Django
database and R2. The import is safe to re-run.

## What is in this folder

| File | In git? | What it does |
| --- | --- | --- |
| `supabase-export/01_staging_public.sql` | no | Raw Supabase rows (public tables, storage metadata) as JSON, into `supabase_legacy.rows` |
| `supabase-export/01b_staging_auth.sql` | no, **sensitive** | Supabase login records with bcrypt hashes, staged the same way |
| `supabase-export/02_transform.sql` | yes | Maps the staged rows onto the Django tables and prints a row-count reconciliation |
| `supabase-export/03_copy_images.py` | yes | Copies every storage object from Supabase Storage to R2 under the same key |

The `01*` files contain customer personal data and password hashes, so git ignores them.
Keep them on the machine that runs the import, and delete them afterwards.

## Before you start

1. Take a fresh export of the Supabase data (the `01*` files) from the live project.
2. Migrate the target database: `python manage.py migrate`.
3. Point `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST` and `DB_PORT` at the target database in `.env`. Keep `STORAGE_BACKEND=r2` and the R2 variables set.
4. Set `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` (migration-only variables, see the main README).

## Run

Run from the backend folder, in this order. Each step stops on the first error.

```bash
# manage.py dbshell connects with the database settings from .env, so no extra setup is needed.
# Arguments after "--" go straight to psql.
PSQL="-v ON_ERROR_STOP=1 -q"

.venv/bin/python manage.py dbshell -- $PSQL -f migration/supabase-export/01_staging_public.sql
.venv/bin/python manage.py dbshell -- $PSQL -f migration/supabase-export/01b_staging_auth.sql
.venv/bin/python manage.py dbshell -- $PSQL -f migration/supabase-export/02_transform.sql   # prints staged vs imported counts

.venv/bin/python migration/supabase-export/03_copy_images.py
```

The last line of step 3 is a reconciliation table. Every `staged` and `imported` pair must match,
except for rows the transform skips on purpose (see below).

After a successful run:

```bash
rm migration/supabase-export/01_staging_public.sql migration/supabase-export/01b_staging_auth.sql
.venv/bin/python manage.py dbshell -- -c "DROP SCHEMA supabase_legacy CASCADE;"   # optional, once you are happy with the data
```

## What is mapped

| Supabase | Django |
| --- | --- |
| `profiles` + `auth.users` | `accounts_user`. The login hash is stored as `supabase_bcrypt$<hash>`, which the backend verifies and then upgrades on the next login. Users with no password get an unusable one and must reset it. |
| `cars` | `cars_car`. Image URLs point at `https://images.cosmara.co.ke/<key>`. |
| `bookings` | `bookings_booking`. `pay_now` is set from the `Mode: Pay Now` note, as the old app did. |
| `reviews`, `airport_pickup_rates`, `airport_pickups`, `tours`, `shop_*`, `partner_applications`, `gallery_events` | Same-named Django tables. Image URLs are rewritten as for cars. |
| `support_requests` | `support_supportrequest`. Supabase used integer IDs, so new UUIDs are generated. |
| Storage objects | R2, same key. `car-images/cars/x.jpg` becomes `cars/x.jpg`. |

## Known gaps (decide before cutover)

- **Payment records.** Supabase kept receipts on the booking and order rows, not in a payments table.
  They stay in the staging schema for reference. The Django `payments_payment` table starts empty,
  so historical receipts are not shown through the new payment API.
- **Skipped rows.** Airport pickups without a customer or rate, and shop orders without a customer,
  are not imported. Staged counts show how many.
- **Empty tables.** `tour_requests`, `wedding_event_requests` and `partner_car_submissions` had no rows.
- **Sessions.** Supabase login sessions are not migrated. Users sign in again once.
- **Emails.** Nothing is re-sent. The import writes no outbox entries.
- **Paystack.** Change the dashboard callback and webhook URLs to the backend before the first live payment.
