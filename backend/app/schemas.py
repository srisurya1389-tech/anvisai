import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _normalise_email(v: str) -> str:
    v = v.strip().lower()
    if not EMAIL_RE.match(v):
        raise ValueError("invalid email address")
    return v


def _require_non_blank(v: str, min_len: int, field_name: str) -> str:
    cleaned = v.strip()
    if len(cleaned) < min_len:
        raise ValueError(f"{field_name} must be at least {min_len} non-whitespace characters")
    return cleaned


def _validate_password_strength(v: str) -> str:
    if len(set(v)) < 4:
        raise ValueError("password is too repetitive; choose a stronger password")
    has_letter = any(c.isalpha() for c in v)
    has_non_letter = any(c.isdigit() or not c.isalnum() for c in v)
    if not (has_letter and has_non_letter):
        raise ValueError("password must include both letters and numbers or symbols")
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

    @field_validator("full_name")
    @classmethod
    def _check_name(cls, v: str) -> str:
        return _require_non_blank(v, 2, "full_name")

    @field_validator("password")
    @classmethod
    def _check_password(cls, v: str) -> str:
        return _validate_password_strength(v)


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

    @field_validator("full_name")
    @classmethod
    def _check_name(cls, v: str) -> str:
        return _require_non_blank(v, 2, "full_name")

    @field_validator("email")
    @classmethod
    def _check_email(cls, v: str | None) -> str | None:
        return _normalise_email(v) if v is not None else None


class PasswordChangeIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=72)
    new_password: str = Field(min_length=10, max_length=72)

    @field_validator("new_password")
    @classmethod
    def _check_new_password(cls, v: str) -> str:
        return _validate_password_strength(v)


class ReportUpdateIn(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=160)
    description: str | None = Field(default=None, min_length=10, max_length=2000)
    color: str | None = Field(default=None, max_length=40)
    brand: str | None = Field(default=None, max_length=60)
    distinctive_marks: str | None = Field(default=None, max_length=600)
    location_name: str | None = Field(default=None, min_length=2, max_length=160)
    zone: str | None = Field(default=None, max_length=80)
    status: Literal["open", "closed"] | None = None

    @field_validator("title")
    @classmethod
    def _check_title(cls, v: str | None) -> str | None:
        return _require_non_blank(v, 3, "title") if v is not None else None

    @field_validator("description")
    @classmethod
    def _check_desc(cls, v: str | None) -> str | None:
        return _require_non_blank(v, 10, "description") if v is not None else None

    @field_validator("location_name")
    @classmethod
    def _check_loc(cls, v: str | None) -> str | None:
        return _require_non_blank(v, 2, "location_name") if v is not None else None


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

    @field_validator("statement")
    @classmethod
    def _check_stmt(cls, v: str) -> str:
        return _require_non_blank(v, 10, "statement")


class ConfirmIn(BaseModel):
    claim_id: int
    code: str = Field(min_length=6, max_length=20)


class PrivateEvidenceIn(BaseModel):
    question: str = Field(min_length=8, max_length=300)
    answer: str = Field(min_length=2, max_length=300)

    @field_validator("question")
    @classmethod
    def _check_q(cls, v: str) -> str:
        return _require_non_blank(v, 8, "question")

    @field_validator("answer")
    @classmethod
    def _check_a(cls, v: str) -> str:
        return _require_non_blank(v, 2, "answer")
