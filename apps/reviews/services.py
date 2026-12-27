from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Avg, Count

from apps.bookings.models import Booking
from apps.cars.models import Car
from apps.core.audit import record
from apps.core.exceptions import BusinessError
from apps.notifications.services import notify_parties
from apps.reviews.models import Review


def recalculate_car_rating(car):
    """Replaces the sync_car_rating trigger. Only approved reviews count."""
    approved = Review.objects.filter(car=car, status="approved")
    stats = approved.aggregate(avg=Avg("rating"), count=Count("id"))
    avg = Decimal(str(stats["avg"] or 0)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    Car.objects.filter(pk=car.pk).update(rating=avg, reviews_count=stats["count"] or 0)


def submit_review(user, booking_id, rating, title="", comment="", author_name=""):
    booking = Booking.objects.select_related("car").filter(pk=booking_id, customer=user).first()
    if booking is None:
        raise BusinessError("Booking not found.", code="not_found")
    if booking.status != "completed":
        raise BusinessError("You can review a car after the booking is completed.", code="not_completed")
    if Review.objects.filter(booking=booking).exists():
        raise BusinessError("You have already reviewed this booking.", code="already_reviewed")
    with transaction.atomic():
        review = Review.objects.create(
            car=booking.car, author=user, booking=booking, rating=rating, title=title,
            comment=comment, author_name=author_name or user.full_name[:80], status="pending",
        )
        record("review.submitted", "review", review.id, actor=user, rating=rating)
    notify_parties(
        key=f"review:{review.id}:submitted", event="Review submitted",
        subject="Thanks for your review", message="We received your review. It will appear once our team has approved it.",
        facts=[("Car", str(booking.car)), ("Rating", f"{rating}/5")],
        customer={"name": user.full_name, "email": user.email, "phone": user.phone},
    )
    return review


def moderate_review(actor, review, status):
    if status not in ("approved", "rejected"):
        raise BusinessError("Choose approved or rejected.", code="invalid_status")
    with transaction.atomic():
        review = Review.objects.select_for_update().get(pk=review.pk)
        review.status = status
        review.save(update_fields=["status", "updated_at"])
        recalculate_car_rating(review.car)
        record("review.moderated", "review", review.id, actor=actor, status=status)
    return review
