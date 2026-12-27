from decimal import ROUND_HALF_UP, Decimal

from django.db import IntegrityError, transaction
from django.db.models import Avg, Count

from apps.core.audit import record
from apps.core.exceptions import BusinessError
from apps.notifications.services import notify_parties
from apps.reviews.models import Review


def author_label(user):
    parts = (user.full_name or "").split()
    if not parts:
        return "Cosmara customer"
    return parts[0] if len(parts) == 1 else f"{parts[0]} {parts[-1][0]}."


def recalculate_car_rating(car):
    """Average of approved reviews, rounded to one decimal place. Replaces the old database trigger."""
    if car is None:
        return
    agg = Review.objects.filter(car=car, status="approved").aggregate(avg=Avg("rating"), n=Count("id"))
    avg = Decimal(str(agg["avg"] or 0)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    car.rating = avg
    car.reviews = agg["n"] or 0
    car.save(update_fields=["rating", "reviews", "updated_at"])


def submit_review(user, booking, rating, comment, title=""):
    if booking.customer_id != user.id or booking.status != "completed" or booking.car_id is None:
        raise BusinessError("You can review a car once its booking is completed.", code="not_reviewable")
    comment = comment.strip()
    if len(comment) < 10:
        raise BusinessError("Write at least 10 characters.", code="comment_short",
                            fields={"comment": ["Write at least 10 characters."]})
    try:
        with transaction.atomic():
            review = Review.objects.create(
                car=booking.car, customer=user, booking=booking, rating=rating, title=title.strip()[:120],
                comment=comment[:1500], author_name=author_label(user), status="pending",
            )
            record("review.submitted", "review", review.id, actor=user)
    except IntegrityError:
        raise BusinessError("You have already reviewed this booking.", code="already_reviewed")
    notify_parties(key=f"review-received:{review.id}", event="Review received",
                   subject="Thank you for your review",
                   message="Your review has been received and will be published once approved.",
                   facts=[("Car", str(booking.car)), ("Rating", f"{rating}/5")],
                   customer={"name": user.full_name, "email": user.email, "phone": user.phone})
    return review


def moderate(actor, review, status):
    if status not in ("approved", "rejected"):
        raise BusinessError("Choose approved or rejected.", code="invalid_status")
    with transaction.atomic():
        review = Review.objects.select_for_update().get(pk=review.pk)
        review.status = status
        review.save(update_fields=["status", "updated_at"])
        recalculate_car_rating(review.car)
        record("review.moderated", "review", review.id, actor=actor, status=status)
    customer = review.customer
    if customer:
        notify_parties(
            key=f"review-moderated:{review.id}:{status}",
            event=f"Review {status}",
            subject="Your review is now live" if status == "approved" else "Update on your review",
            message="Thank you. Your review is now published." if status == "approved"
            else "Your review was not published this time.",
            facts=[("Car", str(review.car) if review.car else "Removed car"), ("Status", status)],
            customer={"name": customer.full_name, "email": customer.email, "phone": customer.phone},
        )
    return review
