from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.deps import ensure_utc
from app.core.enums import (
    RentalEventType,
    RentalStatus,
    ReviewModerationStatus,
    ReviewReportStatus,
)
from app.core.exceptions import AnytimeError
from app.models import AdminAuditLog, Rental, RentalEvent, RentalReview, ReviewReport, User
from app.schemas import (
    AdminReviewModerationRequest,
    RentalReviewCreateRequest,
    ReviewReportCreateRequest,
)


def serialize_review(review: RentalReview, *, rental_code: str = "") -> dict:
    reviewer_name = (
        review.reviewer.profile.full_name
        if review.reviewer and review.reviewer.profile
        else "Participant"
    )
    reviewee_name = (
        review.reviewee.profile.full_name
        if review.reviewee and review.reviewee.profile
        else "Participant"
    )
    return {
        "id": review.id,
        "rental_id": review.rental_id,
        "rental_code": rental_code,
        "item_id": review.item_id,
        "reviewer_id": review.reviewer_id,
        "reviewer_name": reviewer_name,
        "reviewee_id": review.reviewee_id,
        "reviewee_name": reviewee_name,
        "reviewer_role": review.reviewer_role,
        "overall_rating": review.overall_rating,
        "condition_rating": review.condition_rating,
        "communication_rating": review.communication_rating,
        "punctuality_rating": review.punctuality_rating,
        "comment": review.comment,
        "moderation_status": ReviewModerationStatus(review.moderation_status),
        "created_at": ensure_utc(review.created_at),
    }


def serialize_review_report(report: ReviewReport) -> dict:
    return {
        "id": report.id,
        "review_id": report.review_id,
        "reported_by_user_id": report.reported_by_user_id,
        "reason": report.reason,
        "details": report.details,
        "status": ReviewReportStatus(report.status),
        "reviewed_by_admin_id": report.reviewed_by_admin_id,
        "resolution_notes": report.resolution_notes,
        "created_at": ensure_utc(report.created_at),
    }


def create_rental_review(
    db: Session,
    *,
    rental_id: UUID,
    reviewer_id: UUID,
    payload: RentalReviewCreateRequest,
) -> dict:
    """Owner reviews Renter or Renter reviews Owner after rental reaches RETURNED."""
    rental = db.scalar(select(Rental).where(Rental.id == rental_id))
    if rental is None:
        raise AnytimeError(
            code="RENTAL_NOT_FOUND", message="Rental was not found.", status_code=404
        )
    if reviewer_id not in (rental.owner_id, rental.renter_id):
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only rental participants can submit a review for this rental.",
            status_code=403,
        )
    if rental.status not in (
        RentalStatus.RETURNED.value,
        RentalStatus.COMPLETED.value,
    ):
        raise AnytimeError(
            code="RENTAL_NOT_RETURNED",
            message="Reviews can only be submitted after the rental reaches RETURNED status.",
            status_code=409,
        )

    existing = db.scalar(
        select(RentalReview).where(
            RentalReview.rental_id == rental.id,
            RentalReview.reviewer_id == reviewer_id,
        )
    )
    if existing is not None:
        raise AnytimeError(
            code="DUPLICATE_REVIEW",
            message="You have already submitted a review for this rental.",
            status_code=409,
        )

    if reviewer_id == rental.owner_id:
        reviewer_role = "OWNER"
        reviewee_id = rental.renter_id
    else:
        reviewer_role = "RENTER"
        reviewee_id = rental.owner_id

    review = RentalReview(
        rental_id=rental.id,
        item_id=rental.item_id,
        reviewer_id=reviewer_id,
        reviewee_id=reviewee_id,
        reviewer_role=reviewer_role,
        overall_rating=payload.overall_rating,
        condition_rating=payload.condition_rating,
        communication_rating=payload.communication_rating,
        punctuality_rating=payload.punctuality_rating,
        comment=payload.comment.strip(),
        moderation_status=ReviewModerationStatus.PUBLISHED.value,
    )
    db.add(review)
    db.add(
        RentalEvent(
            rental_id=rental.id,
            actor_id=reviewer_id,
            event_type=RentalEventType.REVIEW_SUBMITTED.value,
            from_status=rental.status,
            to_status=rental.status,
            metadata_json={"reviewer_role": reviewer_role, "rating": payload.overall_rating},
        )
    )
    db.commit()

    loaded = db.scalar(
        select(RentalReview)
        .options(
            selectinload(RentalReview.reviewer).selectinload(User.profile),
            selectinload(RentalReview.reviewee).selectinload(User.profile),
        )
        .where(RentalReview.id == review.id)
    )
    assert loaded is not None
    return serialize_review(loaded, rental_code=rental.rental_code)


def list_reviews_for_rental(
    db: Session,
    *,
    rental_id: UUID,
    viewer_id: UUID,
    is_admin: bool,
) -> list[dict]:
    rental = db.scalar(select(Rental).where(Rental.id == rental_id))
    if rental is None:
        raise AnytimeError(
            code="RENTAL_NOT_FOUND", message="Rental was not found.", status_code=404
        )
    if not is_admin and viewer_id not in (rental.owner_id, rental.renter_id):
        raise AnytimeError(
            code="FORBIDDEN",
            message="Not authorized to view participant review details for this rental.",
            status_code=403,
        )
    stmt = (
        select(RentalReview)
        .options(
            selectinload(RentalReview.reviewer).selectinload(User.profile),
            selectinload(RentalReview.reviewee).selectinload(User.profile),
        )
        .where(RentalReview.rental_id == rental.id)
        .order_by(RentalReview.created_at.desc())
    )
    if not is_admin:
        stmt = stmt.where(
            RentalReview.moderation_status.in_(
                [ReviewModerationStatus.PUBLISHED.value, ReviewModerationStatus.REPORTED.value]
            )
        )
    return [serialize_review(r, rental_code=rental.rental_code) for r in db.scalars(stmt).all()]


def list_public_reviews_for_item(db: Session, *, item_id: UUID) -> list[dict]:
    """Public listing reviews excluding hidden/removed reviews and private dispute info."""
    rows = list(
        db.scalars(
            select(RentalReview)
            .options(
                selectinload(RentalReview.reviewer).selectinload(User.profile),
                selectinload(RentalReview.reviewee).selectinload(User.profile),
            )
            .where(
                RentalReview.item_id == item_id,
                RentalReview.moderation_status == ReviewModerationStatus.PUBLISHED.value,
            )
            .order_by(RentalReview.created_at.desc())
        ).all()
    )
    return [serialize_review(r, rental_code="") for r in rows]


def report_review(
    db: Session,
    *,
    review_id: UUID,
    reporter_id: UUID,
    payload: ReviewReportCreateRequest,
) -> dict:
    review = db.scalar(select(RentalReview).where(RentalReview.id == review_id))
    if review is None:
        raise AnytimeError(
            code="REVIEW_NOT_FOUND", message="Review was not found.", status_code=404
        )
    if review.reviewer_id == reporter_id:
        raise AnytimeError(
            code="FORBIDDEN", message="You cannot report your own review.", status_code=403
        )
    if (
        db.scalar(
            select(ReviewReport).where(
                ReviewReport.review_id == review.id,
                ReviewReport.reported_by_user_id == reporter_id,
            )
        )
        is not None
    ):
        raise AnytimeError(
            code="REVIEW_ALREADY_REPORTED",
            message="You have already reported this review.",
            status_code=409,
        )

    report = ReviewReport(
        review_id=review.id,
        reported_by_user_id=reporter_id,
        reason=payload.reason.strip(),
        details=payload.details.strip() if payload.details else None,
        status=ReviewReportStatus.OPEN.value,
    )
    if review.moderation_status == ReviewModerationStatus.PUBLISHED.value:
        review.moderation_status = ReviewModerationStatus.REPORTED.value
    db.add(report)
    db.commit()
    db.refresh(report)
    return serialize_review_report(report)


def list_review_reports_for_admin(db: Session) -> list[dict]:
    rows = list(
        db.scalars(select(ReviewReport).order_by(ReviewReport.created_at.desc())).all()
    )
    return [serialize_review_report(r) for r in rows]


def admin_moderate_review(
    db: Session,
    *,
    review_id: UUID,
    admin_id: UUID,
    payload: AdminReviewModerationRequest,
) -> dict:
    review = db.scalar(
        select(RentalReview)
        .options(
            selectinload(RentalReview.reviewer).selectinload(User.profile),
            selectinload(RentalReview.reviewee).selectinload(User.profile),
        )
        .where(RentalReview.id == review_id)
    )
    if review is None:
        raise AnytimeError(
            code="REVIEW_NOT_FOUND", message="Review was not found.", status_code=404
        )

    prev_status = review.moderation_status
    review.moderation_status = payload.moderation_status.value
    review.moderated_by_admin_id = admin_id
    review.moderation_notes = payload.moderation_notes

    for report in db.scalars(
        select(ReviewReport).where(
            ReviewReport.review_id == review.id,
            ReviewReport.status == ReviewReportStatus.OPEN.value,
        )
    ).all():
        report.status = (
            ReviewReportStatus.DISMISSED.value
            if payload.moderation_status == ReviewModerationStatus.PUBLISHED
            else ReviewReportStatus.ACTION_TAKEN.value
        )
        report.reviewed_by_admin_id = admin_id
        report.resolution_notes = payload.moderation_notes

    db.add(
        AdminAuditLog(
            actor_admin_id=admin_id,
            action="REVIEW_MODERATED",
            entity_type="rental_review",
            entity_id=str(review.id),
            metadata_json={
                "from_status": prev_status,
                "to_status": payload.moderation_status.value,
            },
        )
    )
    db.commit()
    db.refresh(review)
    rental_code = db.scalar(select(Rental.rental_code).where(Rental.id == review.rental_id)) or ""
    return serialize_review(review, rental_code=rental_code)
