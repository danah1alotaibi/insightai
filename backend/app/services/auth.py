"""Authentication rules. Knows about the database, not about HTTP."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import security
from app.core.config import get_settings
from app.models import RefreshToken, User

# A page reloaded twice quickly aborts the first refresh after the server rotated the token,
# so the browser honestly sends the old one again. Inside this window that is not theft.
REUSE_GRACE = timedelta(seconds=15)


class EmailTakenError(Exception):
    pass


def register(db: Session, email: str, full_name: str, password: str) -> User:
    user = User(
        email=email.lower(), full_name=full_name, password_hash=security.hash_password(password)
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:  # the unique index is the real guard against races
        db.rollback()
        raise EmailTakenError from exc
    return user


def authenticate(db: Session, email: str, password: str) -> User | None:
    user = db.scalar(select(User).where(User.email == email.lower()))
    stored = user.password_hash if user else security.DUMMY_HASH
    ok = security.verify_password(password, stored)
    return user if user and ok else None


def issue_refresh_token(db: Session, user: User) -> str:
    raw = security.new_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=security.hash_refresh_token(raw),
            expires_at=datetime.now(UTC) + timedelta(days=get_settings().refresh_token_days),
        )
    )
    db.commit()
    return raw


def consume_refresh_token(db: Session, raw: str) -> User | None:
    """Rotation: each refresh token works once, apart from a few seconds of grace.

    Later reuse suggests theft, so every session of that user ends.
    """
    token = db.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == security.hash_refresh_token(raw))
        .with_for_update()
    )
    if token is None:
        return None
    user = db.get(User, token.user_id)
    if token.revoked_at is not None:
        if token.rotated and datetime.now(UTC) - token.revoked_at < REUSE_GRACE:
            return user
        revoke_all(db, user)
        return None
    if token.expires_at < datetime.now(UTC):
        return None
    token.revoked_at = datetime.now(UTC)
    token.rotated = True
    db.commit()
    return user


def revoke_refresh_token(db: Session, raw: str) -> None:
    db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.token_hash == security.hash_refresh_token(raw),
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=datetime.now(UTC))
    )
    db.commit()


def revoke_all(db: Session, user: User) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    db.execute(update(RefreshToken).where(RefreshToken.user_id == user.id).values(rotated=False))
    user.token_version += 1
    db.commit()
