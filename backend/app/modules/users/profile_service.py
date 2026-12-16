"""Unified profile dashboard, role reputation, privacy preferences, data export & deletion."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.deps import AuthContext, ensure_utc
from app.core.enums import (
    DeliveryLegStatus,
    NegotiationStatus,
    RentalStatus,
    ReviewModerationStatus,
    ReviewSubjectRole,
    SecurityEventSeverity,
    SubscriptionStatus,
    UserRole,
    VerificationScope,
    VerificationStatus,
)
from app.core.exceptions import AnytimeError
from app.models import (
    AuthSession,
    DataExportRequest,
    DeliveryJob,
    Item,
    Notification,
    Rental,
    RentalNegotiation,
    RentalReview,
    User,
    UserMembership,
    UserPreference,
    UserVerification,
)
from app.modules.auth.security_service import record_security_event
from app.schemas import (
    AccountDeletionOut,
    AccountDeletionRequest,
    AvatarUploadOut,
    DataExportOut,
    ProfileDashboardOut,
    PublicProfileOut,
    PublicReviewSummaryOut,
    RoleReputationStatsOut,
    UserPreferencesOut,
    UserPreferencesUpdateRequest,
)
from app.services.redis_service import cache_delete, cache_get_json, cache_set_json
from app.services.storage import (
    StorageProviderProtocol,
    generate_image_thumbnail,
    strip_image_exif,
    validate_image_bytes,
)


def _avg(values: list[int | None]) -> float | None:
    clean = [v for v in values if v is not None]
    if not clean:
        return None
    return round(sum(clean) / len(clean), 2)


def _compute_role_stats(
    db: Session,
    *,
    user_id: UUID,
    is_partner: bool,
) -> tuple[RoleReputationStatsOut, RoleReputationStatsOut, RoleReputationStatsOut | None]:
    active_listings = int(
        db.scalar(
            select(func.count(Item.id)).where(
                Item.owner_id == user_id,
                Item.is_active.is_(True),
            )
        )
        or 0
    )
    owner_completed = int(
        db.scalar(
            select(func.count(Rental.id)).where(
                Rental.owner_id == user_id,
                Rental.status.in_([RentalStatus.RETURNED.value, RentalStatus.COMPLETED.value]),
            )
        )
        or 0
    )
    renter_completed = int(
        db.scalar(
            select(func.count(Rental.id)).where(
                Rental.renter_id == user_id,
                Rental.status.in_([RentalStatus.RETURNED.value, RentalStatus.COMPLETED.value]),
            )
        )
        or 0
    )
    renter_cancelled = int(
        db.scalar(
            select(func.count(Rental.id)).where(
                Rental.renter_id == user_id,
                Rental.status == RentalStatus.CANCELLED.value,
            )
        )
        or 0
    )

    total_owner_negs = int(
        db.scalar(
            select(func.count(RentalNegotiation.id)).where(
                RentalNegotiation.owner_id == user_id
            )
        )
        or 0
    )
    responded_owner_negs = int(
        db.scalar(
            select(func.count(RentalNegotiation.id)).where(
                RentalNegotiation.owner_id == user_id,
                RentalNegotiation.status != NegotiationStatus.REQUESTED.value,
            )
        )
        or 0
    )
    response_rate_pct = (
        round((responded_owner_negs / total_owner_negs) * 100.0, 1)
        if total_owner_negs > 0
        else None
    )

    published_reviews = list(
        db.scalars(
            select(RentalReview)
            .options(selectinload(RentalReview.reviewer).selectinload(User.profile))
            .where(
                RentalReview.reviewee_id == user_id,
                RentalReview.moderation_status == ReviewModerationStatus.PUBLISHED.value,
            )
            .order_by(RentalReview.created_at.desc())
        ).all()
    )

    owner_revs = [
        r for r in published_reviews if r.reviewee_role == ReviewSubjectRole.OWNER.value
    ]
    renter_revs = [
        r for r in published_reviews if r.reviewee_role == ReviewSubjectRole.RENTER.value
    ]
    partner_revs = [
        r
        for r in published_reviews
        if r.reviewee_role == ReviewSubjectRole.DELIVERY_PARTNER.value
    ]

    owner_cats: dict[str, float] = {}
    for k, vals in (
        ("communication", [r.communication_rating for r in owner_revs]),
        ("condition", [r.condition_rating for r in owner_revs]),
        ("accuracy", [r.accuracy_rating for r in owner_revs]),
    ):
        avg_val = _avg(vals)
        if avg_val is not None:
            owner_cats[k] = avg_val

    renter_cats: dict[str, float] = {}
    for k, vals in (
        ("communication", [r.communication_rating for r in renter_revs]),
        ("item_care", [r.item_care_rating or r.condition_rating for r in renter_revs]),
        ("timely_return", [r.punctuality_rating or r.timeliness_rating for r in renter_revs]),
    ):
        avg_val = _avg(vals)
        if avg_val is not None:
            renter_cats[k] = avg_val

    owner_stats = RoleReputationStatsOut(
        role=ReviewSubjectRole.OWNER,
        completed_count=owner_completed,
        active_listings_count=active_listings,
        response_rate_pct=response_rate_pct,
        average_rating=_avg([r.overall_rating for r in owner_revs]),
        review_count=len(owner_revs),
        category_averages=owner_cats,
    )
    renter_stats = RoleReputationStatsOut(
        role=ReviewSubjectRole.RENTER,
        completed_count=renter_completed,
        cancelled_count=renter_cancelled,
        average_rating=_avg([r.overall_rating for r in renter_revs]),
        review_count=len(renter_revs),
        category_averages=renter_cats,
    )

    partner_stats: RoleReputationStatsOut | None = None
    if is_partner:
        completed_deliveries = int(
            db.scalar(
                select(func.count(DeliveryJob.id)).where(
                    DeliveryJob.assigned_partner_id == user_id,
                    DeliveryJob.status.in_(
                        [
                            DeliveryLegStatus.DELIVERED.value,
                            DeliveryLegStatus.RETURNED_TO_ORIGIN.value,
                        ]
                    ),
                )
            )
            or 0
        )
        partner_cats: dict[str, float] = {}
        for k, vals in (
            ("timeliness", [r.timeliness_rating or r.punctuality_rating for r in partner_revs]),
            ("professionalism", [r.professionalism_rating for r in partner_revs]),
            ("item_handling", [r.item_handling_rating or r.condition_rating for r in partner_revs]),
        ):
            avg_val = _avg(vals)
            if avg_val is not None:
                partner_cats[k] = avg_val
        partner_stats = RoleReputationStatsOut(
            role=ReviewSubjectRole.DELIVERY_PARTNER,
            completed_count=completed_deliveries,
            average_rating=_avg([r.overall_rating for r in partner_revs]),
            review_count=len(partner_revs),
            category_averages=partner_cats,
        )

    return owner_stats, renter_stats, partner_stats


def get_public_profile(db: Session, *, user_id: UUID) -> PublicProfileOut:
    """Return explicitly allow-listed public profile & reputation data (cached with TTL)."""
    cache_key = f"public_profile:{user_id}"
    cached = cache_get_json(cache_key)
    if cached is not None:
        return PublicProfileOut.model_validate(cached)

    user = db.scalar(
        select(User)
        .options(
            selectinload(User.profile),
            selectinload(User.role_assignments),
            selectinload(User.delivery_partner_profile),
        )
        .where(User.id == user_id)
    )
    if user is None or not user.is_active or user.suspended_at is not None:
        raise AnytimeError(
            code="USER_NOT_FOUND",
            message="Public profile is unavailable.",
            status_code=404,
        )

    is_partner = user.delivery_partner_profile is not None or any(
        r.role == UserRole.DELIVERY_PARTNER.value and r.is_active
        for r in user.role_assignments
    )
    owner_stats, renter_stats, partner_stats = _compute_role_stats(
        db,
        user_id=user.id,
        is_partner=is_partner,
    )

    id_approved = (
        db.scalar(
            select(UserVerification.id).where(
                UserVerification.user_id == user.id,
                UserVerification.verification_scope == VerificationScope.IDENTITY.value,
                UserVerification.status == VerificationStatus.APPROVED.value,
            )
        )
        is not None
    )

    profile_obj = user.profile
    display_name = (
        (profile_obj.display_name or profile_obj.full_name)
        if profile_obj
        else "Anytime Member"
    )
    allow_reviews = profile_obj.allow_public_reviews if profile_obj else True
    reviews_out: list[PublicReviewSummaryOut] = []
    if allow_reviews:
        rev_rows = list(
            db.scalars(
                select(RentalReview)
                .options(selectinload(RentalReview.reviewer).selectinload(User.profile))
                .where(
                    RentalReview.reviewee_id == user.id,
                    RentalReview.moderation_status == ReviewModerationStatus.PUBLISHED.value,
                )
                .order_by(RentalReview.created_at.desc())
                .limit(20)
            ).all()
        )
        for rev in rev_rows:
            rev_name = (
                rev.reviewer.profile.display_name or rev.reviewer.profile.full_name
                if rev.reviewer and rev.reviewer.profile
                else "Verified User"
            )
            reviews_out.append(
                PublicReviewSummaryOut(
                    id=rev.id,
                    reviewer_name=rev_name,
                    reviewer_role=rev.reviewer_role,
                    reviewee_role=ReviewSubjectRole(rev.reviewee_role),
                    overall_rating=rev.overall_rating,
                    condition_rating=rev.condition_rating,
                    communication_rating=rev.communication_rating,
                    punctuality_rating=rev.punctuality_rating,
                    accuracy_rating=rev.accuracy_rating,
                    item_care_rating=rev.item_care_rating,
                    timeliness_rating=rev.timeliness_rating,
                    professionalism_rating=rev.professionalism_rating,
                    item_handling_rating=rev.item_handling_rating,
                    comment=rev.comment,
                    created_at=ensure_utc(rev.created_at),
                )
            )

    payload = PublicProfileOut(
        user_id=user.id,
        display_name=display_name,
        bio=profile_obj.bio if profile_obj else None,
        city=profile_obj.city if profile_obj else None,
        neighborhood=(
            profile_obj.neighborhood
            if profile_obj and profile_obj.show_neighborhood_publicly
            else None
        ),
        avatar_url=profile_obj.avatar_url if profile_obj else None,
        avatar_thumb_url=profile_obj.avatar_thumb_url if profile_obj else None,
        member_since=ensure_utc(user.created_at),
        is_email_verified=bool(user.email_verified or user.is_verified),
        is_phone_verified=bool(user.phone_verified),
        is_identity_verified=id_approved,
        owner_stats=owner_stats,
        renter_stats=renter_stats,
        partner_stats=partner_stats,
        reviews=reviews_out,
    )
    cache_set_json(cache_key, payload.model_dump(mode="json"), ttl_seconds=300)
    return payload


def get_profile_dashboard(
    db: Session,
    *,
    auth_ctx: AuthContext,
) -> ProfileDashboardOut:
    """Return authenticated user's unified Owner+Renter dashboard & trust status."""
    user = auth_ctx.user
    is_partner = UserRole.DELIVERY_PARTNER in auth_ctx.roles
    owner_stats, renter_stats, partner_stats = _compute_role_stats(
        db,
        user_id=user.id,
        is_partner=is_partner,
    )
    active_memberships = list(
        db.scalars(
            select(UserMembership)
            .options(selectinload(UserMembership.plan))
            .where(
                UserMembership.user_id == user.id,
                UserMembership.status == SubscriptionStatus.ACTIVE.value,
            )
        ).all()
    )
    ver_rows = list(
        db.scalars(
            select(UserVerification)
            .where(UserVerification.user_id == user.id)
            .order_by(UserVerification.created_at.desc())
        ).all()
    )
    ver_map: dict[str, VerificationStatus] = {
        VerificationScope.EMAIL.value: (
            VerificationStatus.APPROVED
            if (user.email_verified or user.is_verified)
            else VerificationStatus.NOT_STARTED
        ),
        VerificationScope.PHONE.value: (
            VerificationStatus.APPROVED
            if user.phone_verified
            else VerificationStatus.NOT_STARTED
        ),
        VerificationScope.IDENTITY.value: VerificationStatus.NOT_STARTED,
    }
    for vr in ver_rows:
        if (
            vr.verification_scope not in ver_map
            or ver_map[vr.verification_scope] == VerificationStatus.NOT_STARTED
        ):
            ver_map[vr.verification_scope] = VerificationStatus(vr.status)

    unread_notifs = int(
        db.scalar(
            select(func.count(Notification.id)).where(
                Notification.user_id == user.id,
                Notification.is_read.is_(False),
            )
        )
        or 0
    )

    return ProfileDashboardOut(
        user_id=user.id,
        member_since=ensure_utc(user.created_at),
        active_memberships_count=len(active_memberships),
        membership_labels=[
            f"{m.plan.role_scope}: {m.plan.name}" for m in active_memberships if m.plan
        ],
        owner_stats=owner_stats,
        renter_stats=renter_stats,
        partner_stats=partner_stats,
        verification_statuses=ver_map,
        unread_notifications_count=unread_notifs,
    )


def upload_user_avatar(
    db: Session,
    *,
    auth_ctx: AuthContext,
    content: bytes,
    content_type: str,
    storage: StorageProviderProtocol,
    api_v1_prefix: str = "/api/v1",
) -> AvatarUploadOut:
    """Validate and upload profile avatar + thumbnail cleanly into private MinIO storage."""
    normalized_mime, _w, _h = validate_image_bytes(
        content,
        expected_mime=content_type,
        max_bytes=5 * 1024 * 1024,
    )
    ext = (
        ".jpg"
        if normalized_mime == "image/jpeg"
        else ".png"
        if normalized_mime == "image/png"
        else ".webp"
    )
    file_uuid = uuid4()
    obj_key = f"avatars/{auth_ctx.user.id}/{file_uuid}{ext}"
    thumb_key = f"avatars/{auth_ctx.user.id}/{file_uuid}_thumb.jpg"
    sanitized_content = strip_image_exif(content, normalized_mime=normalized_mime)
    thumb_bytes = generate_image_thumbnail(sanitized_content, max_size=(320, 320))

    storage.ensure_private_bucket()
    storage.put_object_bytes(
        object_key=obj_key,
        content=sanitized_content,
        content_type=normalized_mime,
    )
    storage.put_object_bytes(
        object_key=thumb_key,
        content=thumb_bytes,
        content_type="image/jpeg",
    )
    avatar_url = f"{api_v1_prefix}/users/avatar-content/{obj_key}"
    thumb_url = f"{api_v1_prefix}/users/avatar-content/{thumb_key}"

    if auth_ctx.user.profile is not None:
        auth_ctx.user.profile.avatar_url = avatar_url
        auth_ctx.user.profile.avatar_thumb_url = thumb_url
        db.commit()
    cache_delete(f"public_profile:{auth_ctx.user.id}")
    return AvatarUploadOut(avatar_url=avatar_url, avatar_thumb_url=thumb_url)


def get_or_create_preferences(db: Session, *, user_id: UUID) -> UserPreferencesOut:
    pref = db.scalar(select(UserPreference).where(UserPreference.user_id == user_id))
    if pref is None:
        pref = UserPreference(user_id=user_id)
        db.add(pref)
        db.commit()
        db.refresh(pref)
    return UserPreferencesOut(
        notify_rentals=pref.notify_rentals,
        notify_negotiations=pref.notify_negotiations,
        notify_chat=pref.notify_chat,
        notify_delivery=pref.notify_delivery,
        notify_reviews=pref.notify_reviews,
        notify_verifications=pref.notify_verifications,
        notify_disputes=pref.notify_disputes,
        show_read_receipts=pref.show_read_receipts,
        quiet_mode_enabled=pref.quiet_mode_enabled,
    )


def update_preferences(
    db: Session,
    *,
    auth_ctx: AuthContext,
    payload: UserPreferencesUpdateRequest,
) -> UserPreferencesOut:
    pref = db.scalar(
        select(UserPreference).where(UserPreference.user_id == auth_ctx.user.id)
    )
    if pref is None:
        pref = UserPreference(user_id=auth_ctx.user.id)
        db.add(pref)
        db.flush()
    for field in (
        "notify_rentals",
        "notify_negotiations",
        "notify_chat",
        "notify_delivery",
        "notify_reviews",
        "notify_verifications",
        "notify_disputes",
        "show_read_receipts",
        "quiet_mode_enabled",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(pref, field, val)
    db.commit()
    db.refresh(pref)
    return UserPreferencesOut(
        notify_rentals=pref.notify_rentals,
        notify_negotiations=pref.notify_negotiations,
        notify_chat=pref.notify_chat,
        notify_delivery=pref.notify_delivery,
        notify_reviews=pref.notify_reviews,
        notify_verifications=pref.notify_verifications,
        notify_disputes=pref.notify_disputes,
        show_read_receipts=pref.show_read_receipts,
        quiet_mode_enabled=pref.quiet_mode_enabled,
    )


def create_personal_data_export(
    db: Session,
    *,
    auth_ctx: AuthContext,
) -> DataExportOut:
    """Compile strictly sanitized personal data export bundle (never includes secrets/hashes)."""
    user = auth_ctx.user
    now = datetime.now(UTC)
    listings = list(
        db.scalars(select(Item).where(Item.owner_id == user.id).limit(200)).all()
    )
    rentals = list(
        db.scalars(
            select(Rental)
            .where((Rental.owner_id == user.id) | (Rental.renter_id == user.id))
            .limit(200)
        ).all()
    )
    reviews = list(
        db.scalars(
            select(RentalReview)
            .where(
                (RentalReview.reviewer_id == user.id)
                | (RentalReview.reviewee_id == user.id)
            )
            .limit(200)
        ).all()
    )
    bundle = {
        "exported_at": now.isoformat(),
        "account": {
            "id": str(user.id),
            "email": user.email,
            "phone": user.phone,
            "roles": [r.value for r in auth_ctx.roles],
            "created_at": ensure_utc(user.created_at).isoformat(),
            "profile": {
                "full_name": user.profile.full_name if user.profile else "",
                "display_name": user.profile.display_name if user.profile else None,
                "city": user.profile.city if user.profile else None,
                "neighborhood": user.profile.neighborhood if user.profile else None,
                "bio": user.profile.bio if user.profile else None,
            },
        },
        "listings": [
            {
                "id": str(it.id),
                "title": it.title,
                "category": it.category,
                "city": it.city,
                "daily_rate_paise": it.daily_rate_paise,
                "is_active": it.is_active,
            }
            for it in listings
        ],
        "rentals": [
            {
                "rental_code": r.rental_code,
                "status": r.status,
                "pickup_mode": r.pickup_mode,
                "return_mode": r.return_mode,
                "agreed_total_paise": r.agreed_total_paise,
                "start_at": ensure_utc(r.start_at).isoformat(),
                "end_at": ensure_utc(r.end_at).isoformat(),
            }
            for r in rentals
        ],
        "reviews": [
            {
                "id": str(rv.id),
                "overall_rating": rv.overall_rating,
                "comment": rv.comment,
                "moderation_status": rv.moderation_status,
            }
            for rv in reviews
        ],
    }
    rec = DataExportRequest(
        user_id=user.id,
        status="READY",
        bundle_json=bundle,
        expires_at=now + timedelta(days=7),
    )
    db.add(rec)
    record_security_event(
        db,
        event_type="DATA_EXPORT_CREATED",
        severity=SecurityEventSeverity.INFO,
        user_id=user.id,
        details={"export_id": str(rec.id)},
    )
    db.commit()
    db.refresh(rec)
    return DataExportOut(
        id=rec.id,
        status=rec.status,
        created_at=ensure_utc(rec.created_at),
        expires_at=ensure_utc(rec.expires_at) if rec.expires_at else None,
        bundle=rec.bundle_json,
    )


def list_personal_data_exports(db: Session, *, auth_ctx: AuthContext) -> list[DataExportOut]:
    rows = list(
        db.scalars(
            select(DataExportRequest)
            .where(DataExportRequest.user_id == auth_ctx.user.id)
            .order_by(DataExportRequest.created_at.desc())
            .limit(10)
        ).all()
    )
    return [
        DataExportOut(
            id=rec.id,
            status=rec.status,
            created_at=ensure_utc(rec.created_at),
            expires_at=ensure_utc(rec.expires_at) if rec.expires_at else None,
            bundle=rec.bundle_json,
        )
        for rec in rows
    ]


def request_account_deletion(
    db: Session,
    *,
    auth_ctx: AuthContext,
    payload: AccountDeletionRequest,
) -> AccountDeletionOut:
    """Record account deletion request after verifying no active rentals remain open."""
    user = auth_ctx.user
    active_rentals = (
        db.scalar(
            select(func.count(Rental.id)).where(
                ((Rental.owner_id == user.id) | (Rental.renter_id == user.id)),
                Rental.status.in_(
                    [
                        RentalStatus.CONFIRMED.value,
                        RentalStatus.PICKUP_PENDING.value,
                        RentalStatus.ACTIVE.value,
                        RentalStatus.RETURN_PENDING.value,
                    ]
                ),
            )
        )
        or 0
    )
    if active_rentals > 0:
        raise AnytimeError(
            code="ACTIVE_RENTALS_EXIST",
            message="Complete or cancel active rentals before requesting account deletion.",
            status_code=409,
        )
    now = datetime.now(UTC)
    user.deletion_requested_at = now
    user.deletion_reason = payload.reason.strip()
    others = list(
        db.scalars(
            select(AuthSession).where(
                AuthSession.user_id == user.id,
                AuthSession.id != auth_ctx.session.id,
                AuthSession.revoked_at.is_(None),
            )
        ).all()
    )
    for sess in others:
        sess.revoked_at = now
        sess.revoked_reason = "ACCOUNT_DELETION_REQUESTED"
    record_security_event(
        db,
        event_type="ACCOUNT_DELETION_REQUESTED",
        severity=SecurityEventSeverity.WARN,
        user_id=user.id,
        details={"reason": payload.reason.strip()},
    )
    db.commit()
    cache_delete(f"public_profile:{user.id}")
    return AccountDeletionOut(
        deletion_requested_at=now,
        status="REQUESTED",
        message="Account deletion request logged for review & retention processing.",
    )
