import uuid
from pathlib import PurePath

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_data_user
from app.core.config import get_settings
from app.db.session import get_db
from app.models import Dataset, User
from app.schemas import AnalyticsRequest, Cleaning, DatasetOut, MappingUpdate
from app.services import analytics, datasets, profiling
from app.services.ingest import IngestError
from app.services.mapping import mapping_error

router = APIRouter(prefix="/datasets", tags=["datasets"])
PREVIEW_ROWS = 20


def owned_dataset(
    dataset_id: uuid.UUID,
    user: User = Depends(get_data_user),
    db: Session = Depends(get_db),
) -> Dataset:
    dataset = datasets.find(db, user, dataset_id)
    if dataset is None:  # 404, not 403: do not reveal that someone else's ID exists
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dataset not found")
    return dataset


def _http(error: IngestError) -> HTTPException:
    codes = {"file_too_large": 413, "file_type": 415, "too_many_datasets": 409}
    return HTTPException(codes.get(error.code, 422), error.code)


@router.get("", response_model=list[DatasetOut])
def list_datasets(user: User = Depends(get_data_user), db: Session = Depends(get_db)):
    query = select(Dataset).where(Dataset.owner_id == user.id).order_by(Dataset.created_at.desc())
    return db.scalars(query).all()


@router.post("/upload", response_model=DatasetOut, status_code=201)
def upload(file: UploadFile, user: User = Depends(get_data_user), db: Session = Depends(get_db)):
    filename = PurePath((file.filename or "").replace("\\", "/")).name
    # Read one byte past the limit: enough to know the file is too large.
    content = file.file.read(get_settings().max_upload_mb * 1024 * 1024 + 1)
    try:
        return datasets.create(db, user, filename, content, name=filename)
    except IngestError as error:
        raise _http(error) from error


@router.post("/demo", response_model=DatasetOut, status_code=201)
def load_demo(user: User = Depends(get_data_user), db: Session = Depends(get_db)):
    try:
        return datasets.create_demo(db, user)
    except IngestError as error:
        raise _http(error) from error


@router.get("/{dataset_id}", response_model=DatasetOut)
def get_dataset(dataset: Dataset = Depends(owned_dataset)):
    return dataset


@router.delete("/{dataset_id}", status_code=204)
def delete_dataset(dataset: Dataset = Depends(owned_dataset), db: Session = Depends(get_db)):
    db.delete(dataset)
    db.commit()


@router.put("/{dataset_id}/mapping", response_model=DatasetOut)
def update_mapping(
    body: MappingUpdate,
    dataset: Dataset = Depends(owned_dataset),
    db: Session = Depends(get_db),
):
    if code := mapping_error(body.mapping, dataset.columns):
        raise HTTPException(422, code)
    dataset.mapping = body.mapping
    dataset.currency = body.currency
    db.commit()
    return dataset


@router.put("/{dataset_id}/cleaning", response_model=DatasetOut)
def update_cleaning(
    body: Cleaning, dataset: Dataset = Depends(owned_dataset), db: Session = Depends(get_db)
):
    dataset.cleaning = body.model_dump()
    if datasets.load_frame(db, dataset).empty:
        db.rollback()
        raise HTTPException(422, "cleaning_removes_all")
    db.commit()
    return dataset


@router.get("/{dataset_id}/profile")
def get_profile(dataset: Dataset = Depends(owned_dataset), db: Session = Depends(get_db)):
    """Quality, statistics, correlation and the first rows, after cleaning."""
    frame = datasets.load_frame(db, dataset)
    head = frame.head(PREVIEW_ROWS)
    preview = [[_cell(value) for value in row] for row in head.itertuples(index=False, name=None)]
    return {**profiling.profile(frame, dataset.columns), "preview": preview}


def _cell(value) -> str | float | None:
    if pd.isna(value):
        return None
    if isinstance(value, pd.Timestamp):
        return value.date().isoformat() if value == value.normalize() else value.isoformat(" ")
    return value


@router.get("/{dataset_id}/options")
def get_options(dataset: Dataset = Depends(owned_dataset), db: Session = Depends(get_db)):
    return analytics.options(datasets.load_roles(db, dataset))


@router.post("/{dataset_id}/analytics")
def run_analytics(
    body: AnalyticsRequest,
    dataset: Dataset = Depends(owned_dataset),
    db: Session = Depends(get_db),
):
    if not dataset.mapping:
        raise HTTPException(422, "mapping_missing")
    return analytics.analyse(
        datasets.load_frame(db, dataset),
        dataset.mapping,
        body.start,
        body.end,
        body.filters,
        body.compare,
    )
