"""Idempotent local account bootstrap; credentials never enter logs."""

import os
import time
from argon2 import PasswordHasher
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from ..core.database import Session, User, Organization, Membership, AuditEvent
from ..domain.contracts import LoginCredentials


def bootstrap_admin():
    if os.getenv("BOOTSTRAP_ADMIN_ENABLED", "false").lower() != "true":
        return
    email = os.getenv("BOOTSTRAP_ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD", "")
    # Validate without including credential values in startup error output.
    try:
        LoginCredentials(email=email, password=password)
        if len(password) < 8:
            raise ValueError()
    except ValueError:
        raise RuntimeError(
            "Bootstrap requires a valid email and an 8–128 character password"
        ) from None
    with Session() as s:
        if s.scalar(select(User).where(User.email == email)):
            return
        account = User(
            email=email,
            password=PasswordHasher().hash(password),
            name="Local administrator",
        )
        try:
            s.add(account)
            s.flush()
            org = Organization(name="Local workspace")
            s.add(org)
            s.flush()
            s.add(Membership(org_id=org.id, user_id=account.id, role="Owner"))
            s.add(
                AuditEvent(
                    user_id=account.id, event="bootstrap.created", created=time.time()
                )
            )
            s.commit()
        except IntegrityError:
            s.rollback()
            if not s.scalar(select(User).where(User.email == email)):
                raise
