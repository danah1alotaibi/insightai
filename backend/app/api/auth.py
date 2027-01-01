from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core import security
from app.core.config import get_settings
from app.core.rate_limit import auth_limiter
from app.db.session import get_db
from app.models import User
from app.schemas import (
    LoginRequest,
    PasswordChange,
    ProfileUpdate,
    RegisterRequest,
    TokenResponse,
    UserOut,
)
from app.services import auth as service

router = APIRouter(tags=["auth"])
COOKIE = "refresh_token"
COOKIE_PATH = "/api/v1/auth"


def _start_session(db: Session, user: User, response: Response) -> TokenResponse:
    """Refresh token goes in an httpOnly cookie, access token in the JSON body."""
    settings = get_settings()
    response.set_cookie(
        COOKIE,
        service.issue_refresh_token(db, user),
        max_age=settings.refresh_token_days * 86400,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
        path=COOKIE_PATH,
    )
    return TokenResponse(
        access_token=security.create_access_token(user.id, user.token_version),
        user=UserOut.model_validate(user),
    )


def _limit(request: Request, action: str) -> None:
    host = request.client.host if request.client else "unknown"
    auth_limiter.check(f"{action}:{host}", get_settings().login_attempts_per_minute)


@router.post("/auth/register", response_model=TokenResponse, status_code=201)
def register(
    body: RegisterRequest, request: Request, response: Response, db: Session = Depends(get_db)
):
    _limit(request, "register")
    try:
        user = service.register(db, body.email, body.full_name, body.password)
    except service.EmailTakenError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered") from exc
    return _start_session(db, user, response)


@router.post("/auth/login", response_model=TokenResponse)
def login(body: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    _limit(request, "login")
    user = service.authenticate(db, body.email, body.password)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    return _start_session(db, user, response)


@router.post("/auth/refresh", response_model=TokenResponse)
def refresh(
    response: Response,
    db: Session = Depends(get_db),
    refresh_token: str | None = Cookie(default=None),
):
    user = service.consume_refresh_token(db, refresh_token) if refresh_token else None
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired")
    return _start_session(db, user, response)


@router.post("/auth/logout", status_code=204)
def logout(
    response: Response,
    db: Session = Depends(get_db),
    refresh_token: str | None = Cookie(default=None),
):
    """Ends this session. An already issued access token lives until it expires."""
    if refresh_token:
        service.revoke_refresh_token(db, refresh_token)
    response.delete_cookie(COOKIE, path=COOKIE_PATH)


@router.get("/users/me", response_model=UserOut)
def read_me(user: User = Depends(get_current_user)):
    return user


@router.patch("/users/me", response_model=UserOut)
def update_me(
    body: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    if body.full_name is not None:
        user.full_name = body.full_name
    if body.llm_consent is not None:
        user.llm_consent = body.llm_consent
    db.commit()
    return user


@router.post("/users/me/password", response_model=TokenResponse)
def change_password(
    body: PasswordChange,
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _limit(request, "password")
    if not security.verify_password(body.current_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is incorrect")
    user.password_hash = security.hash_password(body.new_password)
    service.revoke_all(db, user)  # sign out every other device
    return _start_session(db, user, response)
