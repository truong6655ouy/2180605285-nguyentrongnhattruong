
import uuid
from typing import Any

from sqlmodel import Session, select

from app.core.security import get_password_hash, verify_password
from app.models import (
    User,
    UserCreate,
    UserUpdate,
    Exam,
    ExamAttempt,
    Question,
    QuestionGroup,
    AnswerOption,
    StudentAnswer,
)


# =========================================================
# USER CRUD
# =========================================================

def create_user(*, session: Session, user_create: UserCreate) -> User:
    db_obj = User.model_validate(
        user_create,
        update={"hashed_password": get_password_hash(user_create.password)},
    )

    session.add(db_obj)
    session.commit()
    session.refresh(db_obj)

    return db_obj


def update_user(*, session: Session, db_user: User, user_in: UserUpdate) -> Any:
    user_data = user_in.model_dump(exclude_unset=True)
    extra_data = {}

    if "password" in user_data:
        password = user_data.pop("password")
        extra_data["hashed_password"] = get_password_hash(password)

    db_user.sqlmodel_update(user_data, update=extra_data)

    session.add(db_user)
    session.commit()
    session.refresh(db_user)

    return db_user


def get_user_by_email(*, session: Session, email: str) -> User | None:
    statement = select(User).where(User.email == email)
    return session.exec(statement).first()


# Dummy hash for timing attack prevention
DUMMY_HASH = "$argon2id$v=19$m=65536,t=3,p=4$MjQyZWE1MzBjYjJlZTI0Yw$YTU4NGM5ZTZmYjE2NzZlZjY0ZWY3ZGRkY2U2OWFjNjk"


def authenticate(*, session: Session, email: str, password: str) -> User | None:
    db_user = get_user_by_email(session=session, email=email)

    if not db_user:
        verify_password(password, DUMMY_HASH)
        return None

    verified, updated_password_hash = verify_password(
        password,
        db_user.hashed_password,
    )

    if not verified:
        return None

    if updated_password_hash:
        db_user.hashed_password = updated_password_hash
        session.add(db_user)
        session.commit()
        session.refresh(db_user)

    return db_user


# =========================================================
# EXAM CRUD
# =========================================================

def create_exam(*, session: Session, exam: Exam) -> Exam:
    session.add(exam)
    session.commit()
    session.refresh(exam)
    return exam


def get_exam(*, session: Session, exam_id: uuid.UUID) -> Exam | None:
    return session.get(Exam, exam_id)


def get_exams(*, session: Session, skip: int = 0, limit: int = 100):
    statement = (
        select(Exam)
        .order_by(Exam.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    return session.exec(statement).all()


def update_exam(
    *,
    session: Session,
    db_exam: Exam,
    exam_data: dict,
) -> Exam:
    exam_data["updated_at"] = Exam.model_fields["updated_at"].default_factory()
    db_exam.sqlmodel_update(exam_data)

    session.add(db_exam)
    session.commit()
    session.refresh(db_exam)

    return db_exam


def delete_exam(*, session: Session, exam: Exam) -> None:
    session.delete(exam)
    session.commit()


# =========================================================
# QUESTION GROUP CRUD
# =========================================================

def create_question_group(
    *,
    session: Session,
    group: QuestionGroup,
) -> QuestionGroup:
    session.add(group)
    session.commit()
    session.refresh(group)
    return group


# =========================================================
# QUESTION CRUD
# =========================================================

def create_question(
    *,
    session: Session,
    question: Question,
) -> Question:
    session.add(question)
    session.commit()
    session.refresh(question)
    return question


# =========================================================
# ANSWER OPTION CRUD
# =========================================================

def create_answer_option(
    *,
    session: Session,
    option: AnswerOption,
) -> AnswerOption:
    session.add(option)
    session.commit()
    session.refresh(option)
    return option


# =========================================================
# EXAM ATTEMPT CRUD
# =========================================================

def create_exam_attempt(
    *,
    session: Session,
    attempt: ExamAttempt,
) -> ExamAttempt:
    session.add(attempt)
    session.commit()
    session.refresh(attempt)
    return attempt


def get_exam_attempt(
    *,
    session: Session,
    attempt_id: uuid.UUID,
) -> ExamAttempt | None:
    return session.get(ExamAttempt, attempt_id)


# =========================================================
# STUDENT ANSWER CRUD
# =========================================================

def save_student_answer(
    *,
    session: Session,
    answer: StudentAnswer,
) -> StudentAnswer:
    statement = select(StudentAnswer).where(
        StudentAnswer.attempt_id == answer.attempt_id,
        StudentAnswer.question_id == answer.question_id,
    )

    existing = session.exec(statement).first()

    if existing:
        existing.selected_option_id = answer.selected_option_id
        existing.answered_at = answer.answered_at

        session.add(existing)
        session.commit()
        session.refresh(existing)

        return existing

    session.add(answer)
    session.commit()
    session.refresh(answer)

    return answer
