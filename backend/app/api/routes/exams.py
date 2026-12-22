import uuid
from app.services.word_exam_parser import WordExamParser
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import (
    APIRouter,
    HTTPException,
    status,
    UploadFile,
    File,
    Form,
)

from sqlmodel import Field, SQLModel, col, func, select

from app.api.deps import CurrentUser, SessionDep
from app.models import (
    AnswerOption,
    Exam,
    ExamAttempt,
    Message,
    Question,
    QuestionGroup,
    StudentAnswer,
)

router = APIRouter(prefix="/exams", tags=["exams"])


# =========================================================
# HELPERS
# =========================================================

def _is_exam_owner(exam: Exam, user: Any) -> bool:
    return bool(user.is_superuser or exam.created_by == user.id)


def _require_exam_owner(exam: Exam, user: Any) -> None:
    if not _is_exam_owner(exam, user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions",
        )


def _get_exam_or_404(session: SessionDep, exam_id: uuid.UUID) -> Exam:
    exam = session.get(Exam, exam_id)
    if exam is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam not found",
        )
    return exam


def _utc_datetime(value: datetime) -> datetime:
    """Normalize SQL Server/Python datetimes to timezone-aware UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _get_attempt_deadline(attempt: ExamAttempt, exam: Exam) -> datetime:
    return _utc_datetime(attempt.started_at) + timedelta(minutes=exam.duration)


def _grade_attempt(
    session: SessionDep,
    attempt: ExamAttempt,
    exam: Exam,
    submitted_at: datetime,
) -> "ExamResultPublic":
    questions = session.exec(
        select(Question).where(Question.exam_id == exam.id)
    ).all()

    answers = session.exec(
        select(StudentAnswer).where(
            StudentAnswer.attempt_id == attempt.id
        )
    ).all()

    correct_answers = 0
    answered_questions = 0

    for answer in answers:
        if answer.selected_option_id is None:
            continue

        answered_questions += 1
        option = session.get(AnswerOption, answer.selected_option_id)

        if (
            option is not None
            and option.question_id == answer.question_id
            and option.is_correct
        ):
            correct_answers += 1

    attempt.score = float(correct_answers)
    attempt.status = "submitted"
    attempt.submitted_at = submitted_at

    session.add(attempt)
    session.commit()
    session.refresh(attempt)

    return ExamResultPublic(
        attempt_id=attempt.id,
        exam_id=exam.id,
        total_questions=len(questions),
        answered_questions=answered_questions,
        correct_answers=correct_answers,
        score=attempt.score,
        status=attempt.status,
        submitted_at=attempt.submitted_at,
    )


# =========================================================
# EXAM SCHEMAS
# =========================================================

class ExamCreate(SQLModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = None
    duration: int = Field(default=75, ge=1, le=300)


class ExamUpdate(SQLModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    duration: int | None = Field(default=None, ge=1, le=300)


class ExamPublic(SQLModel):
    id: uuid.UUID
    title: str
    description: str | None
    duration: int
    status: str
    created_by: uuid.UUID
    created_at: datetime
    question_count: int = 0


class ExamsPublic(SQLModel):
    data: list[ExamPublic]
    count: int


# =========================================================
# CREATE / READ / UPDATE / DELETE EXAMS
# =========================================================

@router.post("/", response_model=ExamPublic, status_code=status.HTTP_201_CREATED)
def create_exam(
    *,
    session: SessionDep,
    current_user: CurrentUser,
    exam_in: ExamCreate,
) -> Any:
    if current_user.role != "teacher" and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only teachers can create exams",
        )

    exam = Exam(
        title=exam_in.title.strip(),
        description=exam_in.description,
        duration=exam_in.duration,
        status="draft",
        created_by=current_user.id,
    )
    session.add(exam)
    session.commit()
    session.refresh(exam)
    return exam

@router.get("/", response_model=ExamsPublic)
def read_exams(
    session: SessionDep,
    current_user: CurrentUser,
    skip: int = 0,
    limit: int = 100,
) -> Any:
    skip = max(skip, 0)
    limit = min(max(limit, 1), 200)

    statement = select(Exam)

    if current_user.role == "student":
        statement = statement.where(Exam.status == "published")
    elif not current_user.is_superuser:
        statement = statement.where(Exam.created_by == current_user.id)

    count = session.exec(
        select(func.count()).select_from(statement.subquery())
    ).one()

    exams = session.exec(
        statement.order_by(col(Exam.created_at).desc())
        .offset(skip)
        .limit(limit)
    ).all()

    result = []

    for exam in exams:
        question_count = session.exec(
            select(func.count())
            .select_from(Question)
            .where(Question.exam_id == exam.id)
        ).one()

        exam_data = ExamPublic(
            id=exam.id,
            title=exam.title,
            description=exam.description,
            duration=exam.duration,
            status=exam.status,
            created_by=exam.created_by,
            created_at=exam.created_at,
            question_count=question_count,
        )

        result.append(exam_data)

    return ExamsPublic(data=result, count=count)


@router.get("/{exam_id}", response_model=ExamPublic)
def read_exam(
    exam_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
) -> Any:
    exam = _get_exam_or_404(session, exam_id)

    if current_user.role == "student" and exam.status != "published":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam not found",
        )

    if current_user.role == "teacher":
        _require_exam_owner(exam, current_user)

    return exam


@router.patch("/{exam_id}", response_model=ExamPublic)
def update_exam(
    *,
    exam_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    exam_in: ExamUpdate,
) -> Any:
    exam = _get_exam_or_404(session, exam_id)
    _require_exam_owner(exam, current_user)

    if exam.status != "draft":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only draft exams can be updated",
        )

    update_data = exam_in.model_dump(exclude_unset=True)
    if "title" in update_data and update_data["title"] is not None:
        update_data["title"] = update_data["title"].strip()

    for field_name, value in update_data.items():
        setattr(exam, field_name, value)

    exam.updated_at = datetime.now(UTC)
    session.add(exam)
    session.commit()
    session.refresh(exam)
    return exam


@router.post("/{exam_id}/publish", response_model=ExamPublic)
def publish_exam(
    exam_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
) -> Any:
    exam = _get_exam_or_404(session, exam_id)
    _require_exam_owner(exam, current_user)

    if exam.status != "draft":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only draft exams can be published",
        )

    # Count every question by Question.exam_id, including independent Part 5.
    questions = session.exec(
        select(Question).where(Question.exam_id == exam_id)
    ).all()

    if len(questions) != 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Exam must contain exactly 100 questions. Current: {len(questions)}",
        )

    # Every question must have A-D and exactly one correct answer.
    for question in questions:
        options = session.exec(
            select(AnswerOption).where(
                AnswerOption.question_id == question.id
            )
        ).all()

        labels = {option.label.upper() for option in options}
        correct_count = sum(1 for option in options if option.is_correct)

        if labels != {"A", "B", "C", "D"} or len(options) != 4:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Question {question.id} must have exactly four options A, B, C and D",
            )

        if correct_count != 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Question {question.id} must have exactly one correct answer",
            )

    exam.status = "published"
    exam.updated_at = datetime.now(UTC)
    session.add(exam)
    session.commit()
    session.refresh(exam)
    return exam


@router.delete("/{exam_id}", response_model=Message)
def delete_exam(
    exam_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
) -> Message:
    exam = _get_exam_or_404(session, exam_id)
    _require_exam_owner(exam, current_user)

    if exam.status != "draft":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only draft exams can be deleted",
        )

    # Delete children explicitly to avoid depending on database cascade settings.
    groups = session.exec(
        select(QuestionGroup).where(QuestionGroup.exam_id == exam_id)
    ).all()
    questions = session.exec(
        select(Question).where(Question.exam_id == exam_id)
    ).all()

    for question in questions:
        options = session.exec(
            select(AnswerOption).where(
                AnswerOption.question_id == question.id
            )
        ).all()
        for option in options:
            session.delete(option)
        session.delete(question)

    for group in groups:
        session.delete(group)

    session.delete(exam)
    session.commit()
    return Message(message="Exam deleted successfully")


# =========================================================
# QUESTION GROUPS
# =========================================================

class QuestionGroupCreate(SQLModel):
    part: int = Field(ge=5, le=7)
    passage: str | None = None
    order_index: int = Field(default=1, ge=1)


class QuestionGroupPublic(SQLModel):
    id: uuid.UUID
    exam_id: uuid.UUID
    part: int
    passage: str | None
    order_index: int


@router.post(
    "/{exam_id}/groups",
    response_model=QuestionGroupPublic,
    status_code=status.HTTP_201_CREATED,
)
def create_question_group(
    *,
    exam_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    group_in: QuestionGroupCreate,
) -> Any:
    exam = _get_exam_or_404(session, exam_id)
    _require_exam_owner(exam, current_user)

    if exam.status != "draft":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot modify a published exam",
        )

    if group_in.part == 5:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Part 5 questions do not require a passage group",
        )

    group = QuestionGroup(
        exam_id=exam_id,
        part=group_in.part,
        passage=group_in.passage,
        order_index=group_in.order_index,
    )
    session.add(group)
    session.commit()
    session.refresh(group)
    return group


# =========================================================
# QUESTIONS
# =========================================================

class QuestionCreate(SQLModel):
    group_id: uuid.UUID | None = None
    content: str = Field(min_length=1)
    explanation: str | None = None
    order_index: int = Field(default=1, ge=1)


class QuestionPublic(SQLModel):
    id: uuid.UUID
    group_id: uuid.UUID | None
    content: str
    explanation: str | None
    order_index: int


class QuestionsPublic(SQLModel):
    data: list[QuestionPublic]
    count: int


@router.post(
    "/{exam_id}/questions",
    response_model=QuestionPublic,
    status_code=status.HTTP_201_CREATED,
)
def create_question(
    *,
    exam_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    question_in: QuestionCreate,
) -> Any:
    exam = _get_exam_or_404(session, exam_id)
    _require_exam_owner(exam, current_user)

    if exam.status != "draft":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot modify a published exam",
        )

    if question_in.group_id is not None:
        group = session.get(QuestionGroup, question_in.group_id)
        if group is None or group.exam_id != exam_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Question group does not belong to this exam",
            )
        if group.part == 5:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Part 5 questions must not use a question group",
            )

    question = Question(
        exam_id=exam_id,
        group_id=question_in.group_id,
        content=question_in.content.strip(),
        explanation=question_in.explanation,
        order_index=question_in.order_index,
    )
    session.add(question)
    session.commit()
    session.refresh(question)
    return question


class AnswerOptionCreate(SQLModel):
    label: str = Field(min_length=1, max_length=1)
    content: str = Field(min_length=1)
    is_correct: bool = False


class AnswerOptionPublic(SQLModel):
    id: uuid.UUID
    question_id: uuid.UUID
    label: str
    content: str
    is_correct: bool


@router.post(
    "/questions/{question_id}/options",
    response_model=AnswerOptionPublic,
    status_code=status.HTTP_201_CREATED,
)
def create_answer_option(
    *,
    question_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    option_in: AnswerOptionCreate,
) -> Any:
    question = session.get(Question, question_id)
    if question is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found",
        )

    exam = _get_exam_or_404(session, question.exam_id)
    _require_exam_owner(exam, current_user)

    if exam.status != "draft":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot modify a published exam",
        )

    label = option_in.label.strip().upper()
    if label not in {"A", "B", "C", "D"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Answer label must be A, B, C or D",
        )

    existing = session.exec(
        select(AnswerOption).where(
            AnswerOption.question_id == question_id,
            AnswerOption.label == label,
        )
    ).first()

    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This answer label already exists",
        )

    if option_in.is_correct:
        correct_option = session.exec(
            select(AnswerOption).where(
                AnswerOption.question_id == question_id,
                AnswerOption.is_correct == True,  # noqa: E712
            )
        ).first()
        if correct_option is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This question already has a correct answer",
            )

    option = AnswerOption(
        question_id=question_id,
        label=label,
        content=option_in.content.strip(),
        is_correct=option_in.is_correct,
    )
    session.add(option)
    session.commit()
    session.refresh(option)
    return option


@router.get("/{exam_id}/questions", response_model=QuestionsPublic)
def read_questions(
    exam_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    skip: int = 0,
    limit: int = 100,
) -> Any:
    exam = _get_exam_or_404(session, exam_id)

    if current_user.role == "student" and exam.status != "published":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam not found",
        )
    if current_user.role == "teacher":
        _require_exam_owner(exam, current_user)

    skip = max(skip, 0)
    limit = min(max(limit, 1), 200)

    count = session.exec(
        select(func.count())
        .select_from(Question)
        .where(Question.exam_id == exam_id)
    ).one()

    questions = session.exec(
        select(Question)
        .where(Question.exam_id == exam_id)
        .order_by(Question.order_index)
        .offset(skip)
        .limit(limit)
    ).all()

    return QuestionsPublic(data=questions, count=count)


class AnswerOptionStudentPublic(SQLModel):
    id: uuid.UUID
    question_id: uuid.UUID
    label: str
    content: str


class QuestionDetailPublic(SQLModel):
    id: uuid.UUID
    exam_id: uuid.UUID
    group_id: uuid.UUID | None
    content: str
    explanation: str | None
    order_index: int
    options: list[AnswerOptionStudentPublic]


@router.get("/questions/{question_id}", response_model=QuestionDetailPublic)
def read_question_detail(
    question_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
) -> Any:
    question = session.get(Question, question_id)
    if question is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found",
        )

    exam = _get_exam_or_404(session, question.exam_id)

    if current_user.role == "student" and exam.status != "published":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found",
        )
    if current_user.role == "teacher":
        _require_exam_owner(exam, current_user)

    options = session.exec(
        select(AnswerOption)
        .where(AnswerOption.question_id == question_id)
        .order_by(AnswerOption.label)
    ).all()

    return QuestionDetailPublic(
        id=question.id,
        exam_id=question.exam_id,
        group_id=question.group_id,
        content=question.content,
        # Do not reveal explanations to students during an exam.
        explanation=None if current_user.role == "student" else question.explanation,
        order_index=question.order_index,
        options=[
            AnswerOptionStudentPublic(
                id=option.id,
                question_id=option.question_id,
                label=option.label,
                content=option.content,
            )
            for option in options
        ],
    )


# =========================================================
# EXAM ATTEMPTS
# =========================================================

class ExamAttemptPublic(SQLModel):
    id: uuid.UUID
    exam_id: uuid.UUID
    student_id: uuid.UUID
    started_at: datetime
    submitted_at: datetime | None
    score: float
    status: str


@router.post(
    "/{exam_id}/start",
    response_model=ExamAttemptPublic,
    status_code=status.HTTP_201_CREATED,
)
def start_exam(
    *,
    exam_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
) -> Any:
    if current_user.role != "student":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only students can start an exam",
        )

    exam = _get_exam_or_404(session, exam_id)
    if exam.status != "published":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Published exam not found",
        )

    # Prevent a student from opening multiple active attempts for the same exam.
    active_attempt = session.exec(
        select(ExamAttempt).where(
            ExamAttempt.exam_id == exam_id,
            ExamAttempt.student_id == current_user.id,
            ExamAttempt.status == "in_progress",
        )
    ).first()

    if active_attempt is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"You already have an active attempt: {active_attempt.id}",
        )

    attempt = ExamAttempt(
        exam_id=exam_id,
        student_id=current_user.id,
        started_at=datetime.now(UTC),
        status="in_progress",
        score=0,
    )
    session.add(attempt)
    session.commit()
    session.refresh(attempt)
    return attempt


class StudentAnswerCreate(SQLModel):
    question_id: uuid.UUID
    selected_option_id: uuid.UUID | None = None


class StudentAnswerPublic(SQLModel):
    id: uuid.UUID
    attempt_id: uuid.UUID
    question_id: uuid.UUID
    selected_option_id: uuid.UUID | None
    answered_at: datetime | None


@router.put(
    "/attempts/{attempt_id}/answers",
    response_model=StudentAnswerPublic,
)
def save_answer(
    *,
    attempt_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    answer_in: StudentAnswerCreate,
) -> Any:
    if current_user.role != "student":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only students can submit answers",
        )

    attempt = session.get(ExamAttempt, attempt_id)
    if attempt is None or attempt.student_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam attempt not found",
        )

    if attempt.status != "in_progress":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Exam attempt is not active",
        )

    exam = _get_exam_or_404(session, attempt.exam_id)
    now = datetime.now(UTC)
    deadline = _get_attempt_deadline(attempt, exam)

    if now >= deadline:
        # Lock the attempt. Existing answers remain available for grading.
        result = _grade_attempt(session, attempt, exam, deadline)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Exam time has expired. The attempt was automatically submitted. "
                f"Correct answers: {result.correct_answers}/{result.total_questions}."
            ),
        )

    question = session.get(Question, answer_in.question_id)
    if question is None or question.exam_id != attempt.exam_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Question does not belong to this exam",
        )

    if answer_in.selected_option_id is not None:
        option = session.get(AnswerOption, answer_in.selected_option_id)
        if option is None or option.question_id != question.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid answer option",
            )

    statement = select(StudentAnswer).where(
        StudentAnswer.attempt_id == attempt_id,
        StudentAnswer.question_id == answer_in.question_id,
    )
    existing = session.exec(statement).first()

    if existing is not None:
        existing.selected_option_id = answer_in.selected_option_id
        existing.answered_at = now
        session.add(existing)
        session.commit()
        session.refresh(existing)
        return existing

    answer = StudentAnswer(
        attempt_id=attempt_id,
        question_id=answer_in.question_id,
        selected_option_id=answer_in.selected_option_id,
        answered_at=now,
    )
    session.add(answer)
    session.commit()
    session.refresh(answer)
    return answer


# =========================================================
# SUBMIT / AUTO-GRADE
# =========================================================

class ExamResultPublic(SQLModel):
    attempt_id: uuid.UUID
    exam_id: uuid.UUID
    total_questions: int
    answered_questions: int
    correct_answers: int
    score: float
    status: str
    submitted_at: datetime


@router.post(
    "/attempts/{attempt_id}/submit",
    response_model=ExamResultPublic,
)
def submit_exam(
    *,
    attempt_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
) -> Any:
    if current_user.role != "student":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only students can submit exams",
        )

    attempt = session.get(ExamAttempt, attempt_id)
    if attempt is None or attempt.student_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam attempt not found",
        )

    if attempt.status != "in_progress":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Exam attempt is not active",
        )

    exam = _get_exam_or_404(session, attempt.exam_id)
    now = datetime.now(UTC)
    deadline = _get_attempt_deadline(attempt, exam)

    # Manual submission before deadline uses current time.
    # Submission after deadline is accepted as an automatic expiry submission.
    submitted_at = min(now, deadline)
    return _grade_attempt(session, attempt, exam, submitted_at)


# =========================================================
# WORD DOCUMENT ANALYSIS AND IMPORT
# =========================================================

MAX_WORD_FILE_SIZE = 20 * 1024 * 1024


def _validate_teacher(current_user: Any) -> None:
    if (
        current_user.role != "teacher"
        and not current_user.is_superuser
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only teachers can upload exam documents",
        )


async def _read_word_file(file: UploadFile) -> bytes:
    if not file.filename or not file.filename.lower().endswith(".docx"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .docx files are supported",
        )

    content = await file.read()

    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The Word document is empty",
        )

    if len(content) > MAX_WORD_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File size must not exceed 20 MB",
        )

    return content


def _analyze_word_content(content: bytes) -> dict[str, Any]:
    try:
        parser = WordExamParser(content)
        return parser.analyze()

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot analyze Word document: {exc}",
        ) from exc


# =========================================================
# ANALYZE WORD
# =========================================================

@router.post("/analyze-word")
async def analyze_word(
    current_user: CurrentUser,
    file: UploadFile = File(...),
) -> Any:

    _validate_teacher(current_user)

    try:
        content = await _read_word_file(file)
        parsed_data = _analyze_word_content(content)

        return {
            "success": True,
            "filename": file.filename,
            "student_id": parsed_data["student_id"],
            "paragraph_count": parsed_data["paragraph_count"],
            "table_count": parsed_data["table_count"],
            "line_count": parsed_data["line_count"],
            "tag_count": parsed_data["tag_count"],
            "tag_counts": parsed_data["tag_counts"],
            "part_counts": parsed_data["part_counts"],
            "validation": parsed_data["validation"],
            "questions": parsed_data["questions"],
            "groups": parsed_data["groups"],
            "content": "\n".join(parsed_data["lines"]),
            "message": "Word document analyzed successfully",
        }

    finally:
        await file.close()


# =========================================================
# IMPORT WORD INTO SQL SERVER
# =========================================================

@router.post(
    "/import-word",
    response_model=ExamPublic,
    status_code=status.HTTP_201_CREATED,
)
async def import_exam_from_word(
    session: SessionDep,
    current_user: CurrentUser,
    file: UploadFile = File(...),
    title: str = Form(...),
    description: str | None = Form(default=None),
    duration: int = Form(default=75),
) -> Any:
    """
    Import all Q101-Q200 into a DRAFT exam.

    Incomplete question text/options are preserved as-is so the teacher can
    repair them later. Draft exams are never visible to students. Publishing
    remains protected by the strict validation in publish_exam().
    """
    _validate_teacher(current_user)

    title = title.strip()
    if not title or len(title) > 255:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Exam title must contain 1-255 characters",
        )
    if duration < 1 or duration > 300:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Exam duration must be between 1 and 300 minutes",
        )

    try:
        content = await _read_word_file(file)
        analysis = _analyze_word_content(content)
    finally:
        await file.close()

    questions_data = analysis.get("questions") or []
    groups_data = analysis.get("groups") or []

    # Structural safeguards: only import exactly the requested Q101-Q200 set.
    numbers = [q.get("number") for q in questions_data]
    expected = set(range(101, 201))
    if len(numbers) != 100 or len(set(numbers)) != 100 or set(numbers) != expected:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "message": "Word must contain exactly Q101-Q200 once each.",
                "question_count": len(numbers),
                "missing": sorted(expected - set(n for n in numbers if isinstance(n, int))),
                "unexpected": sorted(set(n for n in numbers if isinstance(n, int)) - expected),
            },
        )

    group_by_tag: dict[str, dict[str, Any]] = {}
    for group_data in groups_data:
        tag = (group_data.get("tag") or "").strip()
        if not tag or tag in group_by_tag:
            continue
        group_by_tag[tag] = group_data

    # Build a reliable range map from GROUP_###_### tags. This also handles
    # Part 7 questions which appear after GROUP_END in the Word document.
    group_for_question: dict[int, str] = {}
    for tag, group_data in group_by_tag.items():
        match = __import__("re").search(r"GROUP_(\d{3})_(\d{3})$", tag)
        if not match:
            continue
        first, last = map(int, match.groups())
        if first < 131 or last > 200 or first > last:
            continue
        for number in range(first, last + 1):
            group_for_question[number] = tag

    try:
        exam = Exam(
            title=title,
            description=description.strip() if description else None,
            duration=duration,
            status="draft",
            created_by=current_user.id,
        )
        session.add(exam)
        session.flush()

        group_id_map: dict[str, uuid.UUID] = {}
        for tag, group_data in group_by_tag.items():
            match = __import__("re").search(r"GROUP_(\d{3})_(\d{3})$", tag)
            if not match:
                continue
            first, last = map(int, match.groups())
            part = 6 if first <= 146 else 7
            group = QuestionGroup(
                exam_id=exam.id,
                part=part,
                passage=(group_data.get("passage") or "").strip() or None,
                order_index=first,
            )
            session.add(group)
            session.flush()
            group_id_map[tag] = group.id

        for question_data in sorted(questions_data, key=lambda item: item["number"]):
            number = question_data["number"]
            part = int(question_data.get("part") or (
                5 if number <= 130 else 6 if number <= 146 else 7
            ))
            tag = question_data.get("group_id") or group_for_question.get(number)
            db_group_id = group_id_map.get(tag)

            # Do not attach a Part 5 question to a passage group.
            if part == 5:
                db_group_id = None

            question = Question(
                exam_id=exam.id,
                group_id=db_group_id,
                content=(question_data.get("content") or "").strip(),
                explanation=(question_data.get("explanation") or "").strip() or None,
                order_index=number,
            )
            session.add(question)
            session.flush()

            options = question_data.get("options") or {}
            correct = (question_data.get("correct_answer") or "").strip().upper()
            # Keep only valid A-D options with non-empty text. Missing options
            # remain missing and will be reported by publish validation.
            for label in ("A", "B", "C", "D"):
                option_text = options.get(label)
                if isinstance(option_text, str) and option_text.strip():
                    session.add(
                        AnswerOption(
                            question_id=question.id,
                            label=label,
                            content=option_text.strip(),
                            is_correct=(correct == label),
                        )
                    )

        session.commit()
        session.refresh(exam)

        question_count = session.exec(
            select(func.count()).select_from(Question).where(Question.exam_id == exam.id)
        ).one()

        return ExamPublic(
            id=exam.id,
            title=exam.title,
            description=exam.description,
            duration=exam.duration,
            status=exam.status,
            created_by=exam.created_by,
            created_at=exam.created_at,
            question_count=question_count,
        )

    except Exception as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to import exam: {str(exc)}",
        ) from exc
