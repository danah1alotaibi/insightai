"""Shared FastAPI dependencies."""

import uuid
from datetime import UTC, datetime

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import security
from app.db.session import get_db
from app.models import ApiKey, User

bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    error = HTTPException(
        status.HTTP_401_UNAUTHORIZED, "Not authenticated", {"WWW-Authenticate": "Bearer"}
    )
    if credentials is None:
        raise error
    try:
        payload = security.decode_access_token(credentials.credentials)
        user_id = uuid.UUID(payload["sub"])
    except (jwt.InvalidTokenError, ValueError) as exc:
        raise error from exc
    user = db.get(User, user_id)
    if user is None or user.token_version != payload["ver"]:
        raise error
    return user


API_KEY_PREFIX = "iai_"


def get_data_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    """For dataset routes: accepts a session token or an API key.

    Account routes use get_current_user, so a leaked key cannot change a password.
    """
    if credentials is None or not credentials.credentials.startswith(API_KEY_PREFIX):
        return get_current_user(credentials, db)
    hashed = security.hash_refresh_token(credentials.credentials)
    key = db.scalar(select(ApiKey).where(ApiKey.key_hash == hashed))
    if key is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid API key")
    key.last_used_at = datetime.now(UTC)
    db.commit()
    return db.get(User, key.user_id)
