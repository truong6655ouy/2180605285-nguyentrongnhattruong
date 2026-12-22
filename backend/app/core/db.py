
from sqlalchemy.engine import URL
from sqlmodel import Session, SQLModel, create_engine, select

from app import crud
from app.core.config import settings
from app.models import User, UserCreate

# Import all models to register their tables in SQLModel metadata
from app import models  # noqa: F401


# SQL Server connection using Windows Authentication
connection_string = (
    "DRIVER={ODBC Driver 17 for SQL Server};"
    r"SERVER=.\SQLEXPRESS;"
    "DATABASE=TOEICReadingDB;"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;"
)

connection_url = URL.create(
    "mssql+pyodbc",
    query={"odbc_connect": connection_string},
)

engine = create_engine(
    connection_url,
    pool_pre_ping=True,
)


def create_db_and_tables() -> None:
    """Create missing database tables."""
    SQLModel.metadata.create_all(engine)


def init_db(session: Session) -> None:
    user = session.exec(
        select(User).where(User.email == settings.FIRST_SUPERUSER)
    ).first()

    if not user:
        user_in = UserCreate(
            email=settings.FIRST_SUPERUSER,
            password=settings.FIRST_SUPERUSER_PASSWORD,
            is_superuser=True,
            role="teacher",
        )
        crud.create_user(session=session, user_create=user_in)
    else:
        user.role = "teacher"
        user.is_superuser = True
        session.add(user)
        session.commit()
