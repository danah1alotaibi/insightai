"""Database tables."""

import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, LargeBinary, String, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    full_name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(String(255))
    # Bumping this number invalidates every access token issued before.
    token_version: Mapped[int] = mapped_column(default=0, server_default="0")
    # Results are sent to an external language model only when this is true.
    llm_consent: Mapped[bool] = mapped_column(default=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # True when it was replaced by a newer token, rather than ended by signing out.
    rotated: Mapped[bool] = mapped_column(default=False, server_default="false")


class Dataset(Base):
    """Metadata only. The rows themselves live in DatasetFile, so lists stay fast."""

    __tablename__ = "datasets"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    row_count: Mapped[int] = mapped_column(default=0, server_default="0")
    is_synthetic: Mapped[bool] = mapped_column(default=False, server_default="false")
    currency: Mapped[str | None] = mapped_column(String(3))
    # [{"name", "type", "invalid"}] as detected at upload
    columns: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")
    # {"revenue": "Sales Amount", ...}: business role -> column name
    mapping: Mapped[dict] = mapped_column(JSON, default=dict, server_default="{}")
    # Cleaning is a recipe applied on read. The uploaded rows are never changed.
    cleaning: Mapped[dict] = mapped_column(JSON, default=dict, server_default="{}")
    warnings: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DatasetFile(Base):
    """Typed rows of one dataset, stored as a Parquet file."""

    __tablename__ = "dataset_files"

    dataset_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("datasets.id", ondelete="CASCADE"), primary_key=True
    )
    content: Mapped[bytes] = mapped_column(LargeBinary)


class ApiKey(Base):
    """Lets an automation such as n8n use the dataset routes, but never the account routes."""

    __tablename__ = "api_keys"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    key_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
