import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _normalise_email(v: str) -> str:
    v = v.strip().lower()
    if not EMAIL_RE.match(v):
        raise ValueError("invalid email address")
    return v


class RegisterIn(BaseModel):
    email: str = Field(max_length=255)
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=10, max_length=72)
    role: Literal["owner", "finder"] = "owner"

    @field_validator("email")
    @classmethod
    def _check_email(cls, v: str) -> str:
        return _normalise_email(v)


class LoginIn(BaseModel):
    email: str = Field(max_length=255)
    password: str = Field(min_length=1, max_length=72)

    @field_validator("email")
    @classmethod
    def _check_email(cls, v: str) -> str:
        return _normalise_email(v)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str


class ProfileUpdateIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: str | None = Field(default=None, max_length=255)

    @field_validator("email")
    @classmethod
    def _check_email(cls, v: str | None) -> str | None:
        return _normalise_email(v) if v is not None else None


class PasswordChangeIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=72)
    new_password: str = Field(min_length=10, max_length=72)


class ReportUpdateIn(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=160)
    description: str | None = Field(default=None, min_length=10, max_length=2000)
    color: str | None = Field(default=None, max_length=40)
    brand: str | None = Field(default=None, max_length=60)
    distinctive_marks: str | None = Field(default=None, max_length=600)
    location_name: str | None = Field(default=None, min_length=2, max_length=160)
    zone: str | None = Field(default=None, max_length=80)
    status: Literal["open", "closed"] | None = None


class AdminReportStatusIn(BaseModel):
    status: Literal["open", "closed", "rejected", "recovered"]
    note: str = Field(default="", max_length=500)


class AdminUserUpdateIn(BaseModel):
    is_active: bool


class TrainModelIn(BaseModel):
    epochs: int = Field(default=60, ge=10, le=300)
    n_queries: int = Field(default=80, ge=20, le=500)


class AnswersIn(BaseModel):
    answers: dict[str, str] = Field(default_factory=dict)  # check_id -> answer


class DecisionIn(BaseModel):
    decision: Literal["approve", "reject"]
    note: str = Field(default="", max_length=500)


class ClaimIn(BaseModel):
    statement: str = Field(min_length=10, max_length=1500)


class ConfirmIn(BaseModel):
    claim_id: int
    code: str = Field(min_length=6, max_length=20)


class PrivateEvidenceIn(BaseModel):
    question: str = Field(min_length=8, max_length=300)
    answer: str = Field(min_length=2, max_length=300)
