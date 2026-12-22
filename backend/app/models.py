
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from pydantic import EmailStr
from sqlalchemy import DateTime, Text, UniqueConstraint
from sqlmodel import Field, SQLModel


def get_datetime_utc() -> datetime:
    return datetime.now(UTC)


# =========================================================
# USER - TAI KHOAN
# =========================================================

class UserBase(SQLModel):
    email: EmailStr = Field(unique=True, index=True, max_length=255)
    is_active: bool = True
    is_superuser: bool = False
    full_name: str | None = Field(default=None, max_length=255)
    role: str = Field(default="student", max_length=20)


class UserCreate(UserBase):
    password: str = Field(min_length=8, max_length=128)


class UserRegister(SQLModel):
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=255)


class UserUpdate(SQLModel):
    email: EmailStr | None = Field(default=None, max_length=255)
    is_active: bool | None = None
    is_superuser: bool | None = None
    full_name: str | None = Field(default=None, max_length=255)
    password: str | None = Field(default=None, min_length=8, max_length=128)
    role: str | None = Field(default=None, max_length=20)


class UserUpdateMe(SQLModel):
    full_name: str | None = Field(default=None, max_length=255)
    email: EmailStr | None = Field(default=None, max_length=255)


class UpdatePassword(SQLModel):
    current_password: str = Field(min_length=8, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class User(UserBase, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    hashed_password: str

    created_at: datetime | None = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),
    )


class UserPublic(UserBase):
    id: uuid.UUID
    created_at: datetime | None = None


class UsersPublic(SQLModel):
    data: list[UserPublic]
    count: int


# =========================================================
# EXAM - DE THI
# =========================================================

class Exam(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)

    title: str = Field(max_length=255, index=True)
    description: str | None = Field(default=None, sa_type=Text)

    duration: int = Field(default=75)
    status: str = Field(default="draft", max_length=20)

    created_by: uuid.UUID = Field(
        foreign_key="user.id",
        nullable=False,
    )

    created_at: datetime = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),
    )

    updated_at: datetime = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),
    )


# =========================================================
# QUESTION GROUP - NHOM BAI DOC
# =========================================================

class QuestionGroup(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)

    exam_id: uuid.UUID = Field(
        foreign_key="exam.id",
        nullable=False,
        ondelete="CASCADE",
    )

    part: int = Field(ge=5, le=7)
    passage: str | None = Field(default=None, sa_type=Text)
    order_index: int = Field(default=1)


# =========================================================
# QUESTION - CAU HOI
# =========================================================

class Question(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)

    exam_id: uuid.UUID = Field(
        foreign_key="exam.id",
        nullable=False,
        ondelete="CASCADE",
    )

    group_id: uuid.UUID | None = Field(
        default=None,
        foreign_key="questiongroup.id",
        nullable=True,
        ondelete="NO ACTION",
    )

    content: str = Field(sa_type=Text)
    explanation: str | None = Field(default=None, sa_type=Text)

    order_index: int = Field(default=1)


# =========================================================
# ANSWER OPTION - CAC LUA CHON
# =========================================================

class AnswerOption(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)

    question_id: uuid.UUID = Field(
        foreign_key="question.id",
        nullable=False,
        ondelete="CASCADE",
    )

    label: str = Field(max_length=1)
    content: str = Field(sa_type=Text)
    is_correct: bool = Field(default=False)


# =========================================================
# EXAM ATTEMPT - LUOT THI
# =========================================================

class ExamAttempt(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)

    exam_id: uuid.UUID = Field(
        foreign_key="exam.id",
        nullable=False,
    )

    student_id: uuid.UUID = Field(
        foreign_key="user.id",
        nullable=False,
    )

    started_at: datetime = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),
    )

    submitted_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )

    score: float = Field(default=0)
    status: str = Field(default="in_progress", max_length=20)


# =========================================================
# STUDENT ANSWER - CAU TRA LOI CUA SINH VIEN
# =========================================================

class StudentAnswer(SQLModel, table=True):
    __table_args__ = (
        UniqueConstraint(
            "attempt_id",
            "question_id",
            name="uq_attempt_question",
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)

    attempt_id: uuid.UUID = Field(
        foreign_key="examattempt.id",
        nullable=False,
        ondelete="CASCADE",
    )

    question_id: uuid.UUID = Field(
        foreign_key="question.id",
        nullable=False,
    )

    selected_option_id: uuid.UUID | None = Field(
        default=None,
        foreign_key="answeroption.id",
        nullable=True,
    )

    answered_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )


# =========================================================
# TEMPORARY ITEM MODEL - OLD FASTAPI TEMPLATE
# =========================================================

class ItemBase(SQLModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=255)


class ItemCreate(ItemBase):
    pass


class ItemUpdate(SQLModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=255)


class Item(ItemBase, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)

    created_at: datetime | None = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),
    )

    owner_id: uuid.UUID = Field(
        foreign_key="user.id",
        nullable=False,
        ondelete="CASCADE",
    )



class ItemPublic(ItemBase):
    id: uuid.UUID
    owner_id: uuid.UUID
    created_at: datetime | None = None


class ItemsPublic(SQLModel):
    data: list[ItemPublic]
    count: int


# =========================================================
# COMMON API MODELS
# =========================================================

class Message(SQLModel):
    message: str


class Token(SQLModel):
    access_token: str
    token_type: str = "bearer"


class TokenPayload(SQLModel):
    sub: str | None = None


class NewPassword(SQLModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)
