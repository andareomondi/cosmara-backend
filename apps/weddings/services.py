from datetime import date

from django.db import transaction

from apps.core.audit import record
from apps.core.exceptions import BusinessError
from apps.notifications.services import notify_parties
from apps.weddings.models import WeddingEventRequest

CAR_TYPES = ["Premium", "Executive", "Luxury SUV", "Classic", "Convertible", "Vans", "Other"]


def _team(req, subject, message, key):
    notify_parties(
        key=key, event=subject, subject=subject, message=message,
        facts=[("Name", req.contact_name), ("Event date", str(req.event_date)), ("Cars", req.car_count),
               ("Budget", f"KES {req.budget_min:,} to {req.budget_max:,}")],
        customer={"name": req.contact_name, "email": req.contact_email, "phone": req.contact_phone},
    )


def create_request(user, **data):
    if data["event_date"] <= date.today():
        raise BusinessError("Choose a future event date.", code="invalid_date",
                            fields={"event_date": ["Choose a future event date."]})
    if data["budget_max"] < data["budget_min"]:
        raise BusinessError("The maximum budget must be at least the minimum.", code="invalid_budget")
    bad = [t for t in data["preferred_car_types"] if t not in CAR_TYPES]
    if bad:
        raise BusinessError("Choose car types from the list.", code="invalid_car_type")
    from apps.cars.models import Car

    if data["sample_car_ids"]:
        found = Car.objects.filter(pk__in=data["sample_car_ids"]).count()
        if found != len(set(map(str, data["sample_car_ids"]))):
            raise BusinessError("One of the sample cars is no longer available.", code="car_missing")
    data["sample_car_ids"] = [str(i) for i in data["sample_car_ids"]]
    with transaction.atomic():
        req = WeddingEventRequest.objects.create(customer=user, **data)
        record("wedding.requested", "wedding_request", req.id, actor=user)
    _team(req, "New wedding transport enquiry", "A new enquiry has come in.", f"wedding-new:{req.id}")
    return req


def mark_contacted(actor, req, method, admin_notes):
    with transaction.atomic():
        req = WeddingEventRequest.objects.select_for_update().get(pk=req.pk)
        if req.status != "new":
            raise BusinessError("Only a new enquiry can be marked as contacted.", code="invalid_transition")
        req.status = "contacted"
        req.contact_method = method
        if admin_notes is not None:
            req.admin_notes = admin_notes
        req.save(update_fields=["status", "contact_method", "admin_notes", "updated_at"])
        record("wedding.contacted", "wedding_request", req.id, actor=actor, method=method)
    return req


def save_quote(actor, req, amount, quote_notes, admin_notes):
    with transaction.atomic():
        req = WeddingEventRequest.objects.select_for_update().get(pk=req.pk)
        if req.status == "contacted":
            pass
        elif req.status == "quoted" and req.payment_status not in ("pending", "paid"):
            pass  # re-quoting an unpaid quote resets its payment
        else:
            raise BusinessError("A quote can only be set after contact.", code="invalid_transition")
        req.status = "quoted"
        req.quote_amount = amount
        req.quote_notes = quote_notes
        req.payment_status = "unpaid"
        req.payment_failure_reason = ""
        if admin_notes is not None:
            req.admin_notes = admin_notes
        req.save()
        record("wedding.quoted", "wedding_request", req.id, actor=actor, amount=amount)
    return req


def close_enquiry(actor, req, status):
    if req.status != "new":
        raise BusinessError("Only a new enquiry can be cancelled or marked as spam.", code="invalid_transition")
    req.status = status
    req.save(update_fields=["status", "updated_at"])
    record("wedding.closed", "wedding_request", req.id, actor=actor, status=status)
    return req


def wedding_paid(req, payment):
    with transaction.atomic():
        req = WeddingEventRequest.objects.select_for_update().get(pk=req.pk)
        if req.payment_status == "paid":
            return
        req.payment_status = "paid"
        req.status = "confirmed"
        req.paid_amount = payment.amount
        req.payment_failure_reason = ""
        req.save()
    _team(req, "Wedding transport paid", "Payment received and the enquiry is confirmed.",
          f"wedding-paid:{req.id}")


def wedding_failed(req, payment, reason):
    WeddingEventRequest.objects.filter(pk=req.pk).exclude(payment_status="paid").update(
        payment_status="failed", payment_failure_reason=reason[:500])
