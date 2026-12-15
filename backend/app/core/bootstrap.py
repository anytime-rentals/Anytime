"""Internal CLI helper to provision an initial ADMIN user outside public registration."""

import argparse

from sqlalchemy import select

from app.core.enums import UserRole
from app.core.security import hash_password
from app.database import get_session_factory
from app.models import User, UserProfile, UserRoleAssignment


def ensure_admin_user(*, email: str, password: str, full_name: str) -> User:
    """Create or elevate an internal Admin user via local CLI only."""
    session = get_session_factory()()
    try:
        normalized_email = email.strip().lower()
        user = session.scalar(select(User).where(User.email == normalized_email))
        if user is None:
            user = User(
                email=normalized_email,
                password_hash=hash_password(password),
                active_role=UserRole.ADMIN.value,
                is_verified=True,
                is_active=True,
            )
            session.add(user)
            session.flush()
            session.add(UserProfile(user_id=user.id, full_name=full_name.strip()))
            session.add(
                UserRoleAssignment(
                    user_id=user.id,
                    role=UserRole.ADMIN.value,
                    is_active=True,
                )
            )
        else:
            existing_admin = session.scalar(
                select(UserRoleAssignment).where(
                    UserRoleAssignment.user_id == user.id,
                    UserRoleAssignment.role == UserRole.ADMIN.value,
                )
            )
            if existing_admin is None:
                session.add(
                    UserRoleAssignment(
                        user_id=user.id,
                        role=UserRole.ADMIN.value,
                        is_active=True,
                    )
                )
            user.active_role = UserRole.ADMIN.value
        session.commit()
        session.refresh(user)
        return user
    finally:
        session.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Create or promote an internal ANYTIME Admin.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--name", default="ANYTIME Admin")
    args = parser.parse_args()
    admin = ensure_admin_user(email=args.email, password=args.password, full_name=args.name)
    print(f"Admin user ready: {admin.email} ({admin.id})")


if __name__ == "__main__":
    main()
