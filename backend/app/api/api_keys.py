"""Keys for automations. Only a signed-in person can manage them, never a key itself."""

import secrets
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import API_KEY_PREFIX, get_current_user
from app.core import security
from app.db.session import get_db
from app.models import ApiKey, User
from app.schemas import ApiKeyCreate, ApiKeyCreated, ApiKeyOut

router = APIRouter(prefix="/api-keys", tags=["automation"])
MAX_KEYS = 5


@router.get("", response_model=list[ApiKeyOut])
def list_keys(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    query = select(ApiKey).where(ApiKey.user_id == user.id).order_by(ApiKey.created_at.desc())
    return db.scalars(query).all()


@router.post("", response_model=ApiKeyCreated, status_code=201)
def create_key(
    body: ApiKeyCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    owned = select(func.count()).select_from(ApiKey).where(ApiKey.user_id == user.id)
    if db.scalar(owned) >= MAX_KEYS:
        raise HTTPException(409, "too_many_keys")
    raw = API_KEY_PREFIX + secrets.token_urlsafe(32)
    key = ApiKey(user_id=user.id, name=body.name, key_hash=security.hash_refresh_token(raw))
    db.add(key)
    db.commit()
    return ApiKeyCreated(**ApiKeyOut.model_validate(key).model_dump(), key=raw)


@router.delete("/{key_id}", status_code=204)
def delete_key(
    key_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    key = db.scalar(select(ApiKey).where(ApiKey.id == key_id, ApiKey.user_id == user.id))
    if key is None:
        raise HTTPException(404, "Key not found")
    db.delete(key)
    db.commit()
