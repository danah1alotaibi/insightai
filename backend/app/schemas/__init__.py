"""Request and response shapes (the API contract)."""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]
Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]


def _strong(value: str) -> str:
    if not any(c.isalpha() for c in value) or not any(c.isdigit() for c in value):
        raise ValueError("Password needs at least one letter and one number")
    return value


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: FullName
    password: Password

    _check = field_validator("password")(_strong)


class LoginRequest(BaseModel):
    email: EmailStr
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]


class ProfileUpdate(BaseModel):
    full_name: FullName | None = None
    llm_consent: bool | None = None


class PasswordChange(BaseModel):
    current_password: Annotated[str, StringConstraints(min_length=1, max_length=128)]
    new_password: Password

    _check = field_validator("new_password")(_strong)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    llm_consent: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


Role = Literal[
    "date",
    "revenue",
    "expenses",
    "profit",
    "units",
    "product",
    "category",
    "region",
    "branch",
    "department",
    "segment",
]
Dimension = Literal["product", "category", "region", "branch", "department", "segment"]


class ColumnInfo(BaseModel):
    name: str
    type: Literal["numeric", "date", "category", "text", "identifier"]
    invalid: int  # values that did not fit the detected type and became missing


class Cleaning(BaseModel):
    drop_duplicates: bool = False
    numeric_missing: Literal["keep", "drop", "median"] = "keep"
    text_missing: Literal["keep", "label"] = "keep"


class DatasetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    row_count: int
    is_synthetic: bool
    currency: str | None
    columns: list[ColumnInfo]
    mapping: dict[Role, str]
    cleaning: Cleaning
    warnings: list[str]
    created_at: datetime


class MappingUpdate(BaseModel):
    mapping: dict[Role, str]
    currency: Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")] | None = None


class AnalyticsRequest(BaseModel):
    start: date | None = None
    end: date | None = None
    filters: dict[Dimension, Annotated[list[str], Field(max_length=200)]] = {}
    compare: Literal["none", "previous_period", "previous_year"] = "previous_period"

    @model_validator(mode="after")
    def _ordered(self):
        if self.start and self.end and self.start > self.end:
            raise ValueError("start must not be after end")
        return self


Lang = Literal["en", "ar"]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: Annotated[str, StringConstraints(max_length=4000)]


class AskRequest(BaseModel):
    question: ShortText
    history: Annotated[list[ChatTurn], Field(max_length=6)] = []


Section = Literal["kpis", "charts", "anomalies", "forecast", "recommendations"]


class ReportRequest(BaseModel):
    lang: Lang = "en"
    sections: Annotated[list[Section], Field(min_length=1)] = [
        "kpis",
        "charts",
        "anomalies",
        "forecast",
        "recommendations",
    ]


class ApiKeyCreate(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class ApiKeyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    created_at: datetime
    last_used_at: datetime | None


class ApiKeyCreated(ApiKeyOut):
    key: str  # shown once, only its hash is stored
