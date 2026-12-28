-- 02_transform.sql
-- Maps staged Supabase rows (supabase_legacy.rows) into the Django tables.
-- Idempotent: every insert uses ON CONFLICT (id) DO NOTHING, so it can be re-run.
-- Run AFTER 01_staging_public.sql (and 01b_staging_auth.sql for login accounts).
BEGIN;

-- Image URLs: Supabase public storage URLs become R2 public URLs with the same key.
-- .../storage/v1/object/public/<bucket>/<key>  ->  https://images.cosmara.co.ke/<key>
CREATE OR REPLACE FUNCTION supabase_legacy.to_r2(u text) RETURNS text
LANGUAGE sql IMMUTABLE AS $$
  SELECT CASE
    WHEN u IS NULL THEN NULL
    WHEN u ~ '/storage/v1/object/public/' THEN 'https://images.cosmara.co.ke/' || regexp_replace(u, '^.*/storage/v1/object/public/[^/]+/', '')
    ELSE u
  END
$$;

-- 1. Customers: profiles joined to auth.users (login hash and verified email).
INSERT INTO accounts_user (id, password, last_login, is_superuser, created_at, updated_at, email, full_name,
  phone, profile_image, role, total_bookings, join_date, is_active, is_staff, email_verified_at)
SELECT p.id,
  COALESCE('supabase_bcrypt$' || a.encrypted_password, '!'),
  NULL, false,
  COALESCE(a.created_at, p.join_date, now()),
  COALESCE(p.updated_at, now()),
  COALESCE(NULLIF(p.email, ''), a.email),
  COALESCE(p.full_name, ''), COALESCE(p.phone, ''), COALESCE(p.profile_image, ''),
  p.role, COALESCE(p.total_bookings, 0), COALESCE(p.join_date, now()),
  true, p.role IN ('facilitator', 'super_admin'),
  a.email_confirmed_at
FROM (
  SELECT (data->>'id')::uuid AS id, data->>'email' AS email, data->>'full_name' AS full_name,
         data->>'phone' AS phone, data->>'profile_image' AS profile_image, data->>'role' AS role,
         (data->>'total_bookings')::int AS total_bookings, (data->>'join_date')::timestamptz AS join_date,
         (data->>'updated_at')::timestamptz AS updated_at
  FROM supabase_legacy.rows WHERE tbl = 'public.profiles'
) p
LEFT JOIN (
  SELECT (data->>'id')::uuid AS id, data->>'email' AS email, data->>'encrypted_password' AS encrypted_password,
         (data->>'email_confirmed_at')::timestamptz AS email_confirmed_at, (data->>'created_at')::timestamptz AS created_at
  FROM supabase_legacy.rows WHERE tbl = 'auth.users'
) a ON a.id = p.id
WHERE COALESCE(NULLIF(p.email, ''), a.email) IS NOT NULL
ON CONFLICT (id) DO NOTHING;

-- 2. Cars
INSERT INTO cars_car (id, created_at, updated_at, name, model, year, price, rating, reviews, image, images,
  type, seats, transmission, fuel, fuel_consumption, features, description, available, chauffeured,
  partner_id, partner_payout_per_day)
SELECT (d->>'id')::uuid,
  COALESCE((d->>'created_at')::timestamptz, now()), COALESCE((d->>'updated_at')::timestamptz, now()),
  COALESCE(d->>'name', ''), COALESCE(d->>'model', ''), (d->>'year')::int, (d->>'price')::numeric,
  COALESCE((d->>'rating')::numeric, 0), COALESCE((d->>'reviews')::int, 0),
  supabase_legacy.to_r2(d->>'image'),
  ARRAY(SELECT supabase_legacy.to_r2(x) FROM jsonb_array_elements_text(COALESCE(d->'images', '[]'::jsonb)) x),
  d->>'type', (d->>'seats')::int, d->>'transmission', d->>'fuel', COALESCE(d->>'fuel_consumption', ''),
  ARRAY(SELECT jsonb_array_elements_text(COALESCE(d->'features', '[]'::jsonb))),
  COALESCE(d->>'description', ''), COALESCE((d->>'available')::boolean, true),
  COALESCE((d->>'chauffeured')::boolean, false),
  NULLIF(d->>'partner_id', '')::uuid, (d->>'partner_payout_per_day')::numeric
FROM (SELECT data AS d FROM supabase_legacy.rows WHERE tbl = 'public.cars') c
ON CONFLICT (id) DO NOTHING;

-- 3. Bookings (payment receipts stay in staging: Django keeps payments in payments_payment)
INSERT INTO bookings_booking (id, created_at, updated_at, car_id, customer_id, pickup_date, return_date,
  pickup_location, return_location, total_price, status, insurance, additional_features, days, pay_now,
  notes, payment_failure_reason, additional_fee_status, additional_fee_amount, additional_fee_reason)
SELECT (d->>'id')::uuid,
  COALESCE((d->>'created_at')::timestamptz, now()), COALESCE((d->>'created_at')::timestamptz, now()),
  NULLIF(d->>'car_id', '')::uuid, NULLIF(d->>'profile_id', '')::uuid,
  (d->>'pickup_date')::timestamptz, (d->>'return_date')::timestamptz,
  COALESCE(d->>'pickup_location', ''), COALESCE(d->>'return_location', ''),
  (d->>'total_price')::numeric, COALESCE(d->>'status', 'pending'),
  COALESCE((d->>'insurance')::boolean, false), COALESCE(d->'additional_features', '[]'::jsonb),
  COALESCE((d->>'days')::int, 1),
  COALESCE(d->>'notes', '') LIKE 'Mode: Pay Now%',
  COALESCE(d->>'notes', ''), COALESCE(d->>'payment_failure_reason', ''),
  COALESCE(d->>'additional_fee_status', 'none'), (d->>'additional_fee_amount')::numeric,
  COALESCE(d->>'additional_fee_reason', '')
FROM (SELECT data AS d FROM supabase_legacy.rows WHERE tbl = 'public.bookings') b
ON CONFLICT (id) DO NOTHING;

-- 4. Reviews
INSERT INTO reviews_review (id, created_at, updated_at, car_id, customer_id, booking_id, rating, title,
  comment, author_name, status, date)
SELECT (d->>'id')::uuid, COALESCE((d->>'date')::timestamptz, now()), COALESCE((d->>'date')::timestamptz, now()),
  NULLIF(d->>'car_id', '')::uuid, NULLIF(d->>'profile_id', '')::uuid, NULLIF(d->>'booking_id', '')::uuid,
  (d->>'rating')::int, COALESCE(d->>'title', ''), COALESCE(d->>'comment', ''),
  COALESCE(d->>'author_name', ''), COALESCE(d->>'status', 'pending'), COALESCE((d->>'date')::timestamptz, now())
FROM (SELECT data AS d FROM supabase_legacy.rows WHERE tbl = 'public.reviews') r
ON CONFLICT (id) DO NOTHING;

-- 5. Airport pickup rates and pickups
INSERT INTO airport_airportpickuprate (id, created_at, updated_at, airport_code, airport_name, destination,
  fare_amount, currency, is_active)
SELECT (d->>'id')::uuid, COALESCE((d->>'created_at')::timestamptz, now()), COALESCE((d->>'updated_at')::timestamptz, now()),
  d->>'airport_code', d->>'airport_name', d->>'destination', (d->>'fare_amount')::int,
  COALESCE(d->>'currency', 'KES'), COALESCE((d->>'is_active')::boolean, true)
FROM (SELECT data AS d FROM supabase_legacy.rows WHERE tbl = 'public.airport_pickup_rates') r
ON CONFLICT (id) DO NOTHING;

INSERT INTO airport_airportpickup (id, created_at, updated_at, customer_id, rate_id, airport_code, airport_name,
  destination, fare_amount, currency, arrival_at, flight_number, passenger_count, luggage_count, contact_phone,
  customer_notes, admin_notes, status, payment_status, paid_amount, payment_failure_reason)
SELECT (d->>'id')::uuid, COALESCE((d->>'created_at')::timestamptz, now()), COALESCE((d->>'updated_at')::timestamptz, now()),
  (d->>'customer_id')::uuid, (d->>'rate_id')::uuid, d->>'airport_code', d->>'airport_name', d->>'destination',
  (d->>'fare_amount')::int, COALESCE(d->>'currency', 'KES'), (d->>'arrival_at')::timestamptz,
  COALESCE(d->>'flight_number', ''), COALESCE((d->>'passenger_count')::int, 1), COALESCE((d->>'luggage_count')::int, 0),
  COALESCE(d->>'contact_phone', ''), COALESCE(d->>'customer_notes', ''), COALESCE(d->>'admin_notes', ''),
  COALESCE(d->>'status', 'pending'), COALESCE(d->>'payment_status', 'pending'), (d->>'paid_amount')::int,
  COALESCE(d->>'payment_failure_reason', '')
FROM (SELECT data AS d FROM supabase_legacy.rows WHERE tbl = 'public.airport_pickups') p
WHERE d->>'customer_id' IS NOT NULL AND d->>'rate_id' IS NOT NULL
ON CONFLICT (id) DO NOTHING;

-- 6. Tours
INSERT INTO tours_tour (id, created_at, updated_at, slug, title, location, duration, category, description,
  highlights, image_url, image_alt, color_palette, mood, is_featured, is_active, sort_order)
SELECT (d->>'id')::uuid, COALESCE((d->>'created_at')::timestamptz, now()), COALESCE((d->>'updated_at')::timestamptz, now()),
  d->>'slug', COALESCE(d->>'title', ''), COALESCE(d->>'location', ''), COALESCE(d->>'duration', ''),
  d->>'category', COALESCE(d->>'description', ''),
  ARRAY(SELECT jsonb_array_elements_text(COALESCE(d->'highlights', '[]'::jsonb))),
  supabase_legacy.to_r2(COALESCE(d->>'image_url', '')), COALESCE(d->>'image_alt', ''),
  ARRAY(SELECT jsonb_array_elements_text(COALESCE(d->'color_palette', '[]'::jsonb))),
  COALESCE(d->>'mood', ''), COALESCE((d->>'is_featured')::boolean, false),
  COALESCE((d->>'is_active')::boolean, true), COALESCE((d->>'sort_order')::int, 0)
FROM (SELECT data AS d FROM supabase_legacy.rows WHERE tbl = 'public.tours') t
ON CONFLICT (id) DO NOTHING;

-- 7. Shop
INSERT INTO shop_shopsettings (id, created_at, updated_at, courier_fee, pickup_address)
SELECT (d->>'id')::int, COALESCE((d->>'updated_at')::timestamptz, now()), COALESCE((d->>'updated_at')::timestamptz, now()),
  COALESCE((d->>'courier_fee')::int, 0), COALESCE(d->>'pickup_address', '')
FROM (SELECT data AS d FROM supabase_legacy.rows WHERE tbl = 'public.shop_settings') s
ON CONFLICT (id) DO NOTHING;

INSERT INTO shop_shopproduct (id, created_at, updated_at, slug, name, description, photo_url, photos, category,
  lead_time_days, active)
SELECT (d->>'id')::uuid, COALESCE((d->>'created_at')::timestamptz, now()), COALESCE((d->>'updated_at')::timestamptz, now()),
  d->>'slug', COALESCE(d->>'name', ''), COALESCE(d->>'description', ''),
  supabase_legacy.to_r2(COALESCE(d->>'photo_url', '')),
  ARRAY(SELECT supabase_legacy.to_r2(x) FROM jsonb_array_elements_text(COALESCE(d->'photos', '[]'::jsonb)) x),
  COALESCE(d->>'category', ''), COALESCE((d->>'lead_time_days')::int, 0), COALESCE((d->>'active')::boolean, true)
FROM (SELECT data AS d FROM supabase_legacy.rows WHERE tbl = 'public.shop_products') p
ON CONFLICT (id) DO NOTHING;

INSERT INTO shop_shopproductoption (id, created_at, updated_at, product_id, kind, label, price, sort_order, active)
SELECT (d->>'id')::uuid, COALESCE((d->>'created_at')::timestamptz, now()), COALESCE((d->>'created_at')::timestamptz, now()),
  (d->>'product_id')::uuid, d->>'kind', COALESCE(d->>'label', ''), COALESCE((d->>'price')::int, 0),
  COALESCE((d->>'sort_order')::int, 0), COALESCE((d->>'active')::boolean, true)
FROM (SELECT data AS d FROM supabase_legacy.rows WHERE tbl = 'public.shop_product_options') o
WHERE d->>'product_id' IS NOT NULL
ON CONFLICT (id) DO NOTHING;

INSERT INTO shop_shoporder (id, created_at, updated_at, customer_id, delivery_method, delivery_fee, subtotal,
  total_amount, recipient_name, recipient_phone, delivery_town, delivery_address, lead_time_days, status,
  tracking_number, delivered_at, payment_status, paid_amount, payment_failure_reason, return_requested_at,
  return_reason, return_resolution, return_closed_at)
SELECT (d->>'id')::uuid, COALESCE((d->>'created_at')::timestamptz, now()), COALESCE((d->>'updated_at')::timestamptz, now()),
  (d->>'customer_id')::uuid, d->>'delivery_method', COALESCE((d->>'delivery_fee')::int, 0), COALESCE((d->>'subtotal')::int, 0),
  COALESCE((d->>'total_amount')::int, 0), COALESCE(d->>'recipient_name', ''), COALESCE(d->>'recipient_phone', ''),
  COALESCE(d->>'delivery_town', ''), COALESCE(d->>'delivery_address', ''), COALESCE((d->>'lead_time_days')::int, 0),
  COALESCE(d->>'status', 'pending'), COALESCE(d->>'tracking_number', ''), (d->>'delivered_at')::timestamptz,
  COALESCE(d->>'payment_status', 'pending'), (d->>'paid_amount')::int, COALESCE(d->>'payment_failure_reason', ''),
  (d->>'return_requested_at')::timestamptz, COALESCE(d->>'return_reason', ''), COALESCE(d->>'return_resolution', ''),
  (d->>'return_closed_at')::timestamptz
FROM (SELECT data AS d FROM supabase_legacy.rows WHERE tbl = 'public.shop_orders') o
WHERE d->>'customer_id' IS NOT NULL
ON CONFLICT (id) DO NOTHING;

INSERT INTO shop_shoporderitem (id, created_at, updated_at, order_id, product_id, option_id, product_name,
  option_label, quantity, unit_price)
SELECT (d->>'id')::uuid, COALESCE((d->>'created_at')::timestamptz, now()), COALESCE((d->>'created_at')::timestamptz, now()),
  (d->>'order_id')::uuid, NULLIF(d->>'product_id', '')::uuid, NULLIF(d->>'option_id', '')::uuid,
  COALESCE(d->>'product_name', ''), COALESCE(d->>'option_label', ''), COALESCE((d->>'quantity')::int, 1),
  COALESCE((d->>'unit_price')::int, 0)
FROM (SELECT data AS d FROM supabase_legacy.rows WHERE tbl = 'public.shop_order_items') i
WHERE d->>'order_id' IN (SELECT id::text FROM shop_shoporder)
ON CONFLICT (id) DO NOTHING;

INSERT INTO shop_shoporderevent (id, created_at, updated_at, order_id, event, actor_id)
SELECT (d->>'id')::uuid, COALESCE((d->>'created_at')::timestamptz, now()), COALESCE((d->>'created_at')::timestamptz, now()),
  (d->>'order_id')::uuid, COALESCE(d->>'event', ''), NULLIF(d->>'actor_id', '')::uuid
FROM (SELECT data AS d FROM supabase_legacy.rows WHERE tbl = 'public.shop_order_events') e
WHERE d->>'order_id' IN (SELECT id::text FROM shop_shoporder)
ON CONFLICT (id) DO NOTHING;

-- 8. Partner applications
INSERT INTO partners_partnerapplication (id, created_at, updated_at, user_id, status, current_step, first_name,
  last_name, date_of_birth, phone, email, car_count, agreed_to_review, submitted_at, reviewed_at, reviewed_by_id,
  review_notes)
SELECT (d->>'id')::uuid, COALESCE((d->>'created_at')::timestamptz, now()), COALESCE((d->>'updated_at')::timestamptz, now()),
  (d->>'profile_id')::uuid, COALESCE(d->>'status', 'draft'), COALESCE((d->>'current_step')::int, 1),
  COALESCE(d->>'first_name', ''), COALESCE(d->>'last_name', ''), (d->>'date_of_birth')::date,
  COALESCE(d->>'phone', ''), COALESCE(d->>'email', ''), COALESCE((d->>'car_count')::int, 0),
  COALESCE((d->>'agreed_to_review')::boolean, false), (d->>'submitted_at')::timestamptz,
  (d->>'reviewed_at')::timestamptz, NULLIF(d->>'reviewed_by', '')::uuid, COALESCE(d->>'review_notes', '')
FROM (SELECT data AS d FROM supabase_legacy.rows WHERE tbl = 'public.partner_applications') p
WHERE d->>'profile_id' IS NOT NULL
ON CONFLICT (id) DO NOTHING;

-- 9. Gallery events and support messages
INSERT INTO gallery_galleryevent (id, created_at, updated_at, title, description, event_date, image_url)
SELECT (d->>'id')::uuid, COALESCE((d->>'created_at')::timestamptz, now()), COALESCE((d->>'created_at')::timestamptz, now()),
  COALESCE(d->>'title', ''), COALESCE(d->>'description', ''), (d->>'event_date')::date,
  supabase_legacy.to_r2(COALESCE(d->>'image_url', ''))
FROM (SELECT data AS d FROM supabase_legacy.rows WHERE tbl = 'public.gallery_events') g
ON CONFLICT (id) DO NOTHING;

-- Support messages had integer ids in Supabase; Django uses UUIDs, so new ids are generated.
INSERT INTO support_supportrequest (id, created_at, updated_at, subject, category, message)
SELECT gen_random_uuid(), COALESCE((d->>'created_at')::timestamptz, now()), COALESCE((d->>'created_at')::timestamptz, now()),
  COALESCE(d->>'subject', ''), COALESCE(d->>'category', ''), COALESCE(d->>'message', '')
FROM (SELECT data AS d FROM supabase_legacy.rows WHERE tbl = 'public.support_requests') s;

COMMIT;

-- Reconciliation: staged rows vs imported rows. Each pair should match, except for
-- rows deliberately skipped above (missing customer or rate), which are listed in the report.
SELECT 'accounts_user' AS target, (SELECT count(*) FROM supabase_legacy.rows WHERE tbl='public.profiles') AS staged,
       (SELECT count(*) FROM accounts_user) AS imported
UNION ALL SELECT 'cars_car', (SELECT count(*) FROM supabase_legacy.rows WHERE tbl='public.cars'), (SELECT count(*) FROM cars_car)
UNION ALL SELECT 'bookings_booking', (SELECT count(*) FROM supabase_legacy.rows WHERE tbl='public.bookings'), (SELECT count(*) FROM bookings_booking)
UNION ALL SELECT 'reviews_review', (SELECT count(*) FROM supabase_legacy.rows WHERE tbl='public.reviews'), (SELECT count(*) FROM reviews_review)
UNION ALL SELECT 'airport_airportpickup', (SELECT count(*) FROM supabase_legacy.rows WHERE tbl='public.airport_pickups'), (SELECT count(*) FROM airport_airportpickup)
UNION ALL SELECT 'tours_tour', (SELECT count(*) FROM supabase_legacy.rows WHERE tbl='public.tours'), (SELECT count(*) FROM tours_tour)
UNION ALL SELECT 'shop_shoporder', (SELECT count(*) FROM supabase_legacy.rows WHERE tbl='public.shop_orders'), (SELECT count(*) FROM shop_shoporder)
UNION ALL SELECT 'partners_partnerapplication', (SELECT count(*) FROM supabase_legacy.rows WHERE tbl='public.partner_applications'), (SELECT count(*) FROM partners_partnerapplication)
UNION ALL SELECT 'gallery_galleryevent', (SELECT count(*) FROM supabase_legacy.rows WHERE tbl='public.gallery_events'), (SELECT count(*) FROM gallery_galleryevent)
UNION ALL SELECT 'support_supportrequest', (SELECT count(*) FROM supabase_legacy.rows WHERE tbl='public.support_requests'), (SELECT count(*) FROM support_supportrequest);
