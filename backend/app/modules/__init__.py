"""
Domain modules registry for ANYTIME.

Planned vertical modules (implemented across M1-M6, not duplicated):
- auth: Single-account registration, JWT auth, RBAC dependencies
- listings: Rental-only items, pricing, availability windows, geo search
- rentals: Negotiation, Rental ID & Rental Pass generation, independent pickup/return
- delivery: Optional delivery leg dispatch, partner acceptance, OTP handover/return
- memberships: Configurable membership plans and entitlements
- evidence_disputes: Condition photos/videos, OTP handover/return proofs, reviews, disputes
- admin: Internal governance, plan config, dispute adjudication
"""

PLANNED_MODULES: tuple[str, ...] = (
    "auth",
    "listings",
    "rentals",
    "delivery",
    "memberships",
    "evidence_disputes",
    "admin",
)
