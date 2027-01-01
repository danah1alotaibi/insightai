"""Saving and loading datasets. Every lookup needs the owner, so isolation lives in one place."""

import io
import uuid

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Dataset, DatasetFile, User
from app.services import analytics, demo_data
from app.services.ingest import IngestError, parse_file
from app.services.mapping import suggest_mapping
from app.services.profiling import apply_cleaning


def find(db: Session, user: User, dataset_id: uuid.UUID) -> Dataset | None:
    return db.scalar(select(Dataset).where(Dataset.id == dataset_id, Dataset.owner_id == user.id))


def create(
    db: Session, user: User, filename: str, content: bytes, *, name: str, synthetic: bool = False
) -> Dataset:
    owned = db.scalar(select(func.count()).select_from(Dataset).where(Dataset.owner_id == user.id))
    if owned >= get_settings().max_datasets_per_user:
        raise IngestError("too_many_datasets")
    table = parse_file(filename, content)
    dataset = Dataset(
        id=uuid.uuid4(),
        owner_id=user.id,
        name=name[:200],
        row_count=len(table.frame),
        is_synthetic=synthetic,
        currency="SAR" if synthetic else None,
        columns=table.columns,
        mapping=suggest_mapping(table.columns),
        cleaning={},
        warnings=table.warnings,
    )
    buffer = io.BytesIO()
    table.frame.to_parquet(buffer, index=False)
    db.add(dataset)
    db.flush()
    db.add(DatasetFile(dataset_id=dataset.id, content=buffer.getvalue()))
    db.commit()
    return dataset


def create_demo(db: Session, user: User) -> Dataset:
    """Loading the demo twice returns the same dataset."""
    existing = db.scalar(
        select(Dataset).where(Dataset.owner_id == user.id, Dataset.is_synthetic).limit(1)
    )
    if existing:
        return existing
    return create(db, user, "demo.csv", demo_data.demo_csv(), name=demo_data.NAME, synthetic=True)


def load_frame(db: Session, dataset: Dataset) -> pd.DataFrame:
    """The uploaded rows with the user's cleaning recipe applied."""
    file = db.get(DatasetFile, dataset.id)
    return apply_cleaning(pd.read_parquet(io.BytesIO(file.content)), dataset.cleaning)


def load_roles(db: Session, dataset: Dataset) -> pd.DataFrame:
    """The same rows with columns renamed to business roles. Used by all analysis."""
    return analytics.by_role(load_frame(db, dataset), dataset.mapping)
