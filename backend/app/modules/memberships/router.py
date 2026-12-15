from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, get_current_auth_context
from app.core.enums import MembershipRoleScope
from app.database import get_db
from app.modules.memberships.service import (
    cancel_user_membership,
    get_user_memberships_and_entitlements,
    list_active_plans,
    subscribe_user_to_plan,
)
from app.schemas import (
    MembershipPlanOut,
    MyMembershipsOut,
    SubscribePlanRequest,
    UserMembershipOut,
)

router = APIRouter(prefix="/memberships", tags=["memberships"])


@router.get("/plans", response_model=list[MembershipPlanOut])
def get_membership_plans(
    db: Annotated[Session, Depends(get_db)],
    role_scope: Annotated[MembershipRoleScope | None, Query()] = None,
) -> list[MembershipPlanOut]:
    """List active configurable membership plans from the database."""
    return list_active_plans(db, role_scope=role_scope)


@router.get("/me", response_model=MyMembershipsOut)
def get_my_memberships(
    auth_ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
) -> MyMembershipsOut:
    """Retrieve current user's subscriptions and resolved entitlements."""
    return get_user_memberships_and_entitlements(db, auth_ctx.user.id)


@router.post("/subscribe", response_model=UserMembershipOut)
def subscribe_plan(
    payload: SubscribePlanRequest,
    auth_ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
) -> UserMembershipOut:
    """Activate a database-configured membership plan for the current account."""
    return subscribe_user_to_plan(
        db,
        user_id=auth_ctx.user.id,
        user_roles=auth_ctx.roles,
        plan_id=payload.plan_id,
    )


@router.post("/{membership_id}/cancel", response_model=UserMembershipOut)
def cancel_plan(
    membership_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
) -> UserMembershipOut:
    """Cancel an active membership subscription."""
    return cancel_user_membership(
        db,
        user_id=auth_ctx.user.id,
        membership_id=membership_id,
    )
