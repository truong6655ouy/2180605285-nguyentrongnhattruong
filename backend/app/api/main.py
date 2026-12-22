
from fastapi import APIRouter

from app.api.routes import exams, items, login, private, users, utils
from app.core.config import settings

api_router = APIRouter()

api_router.include_router(login.router)
api_router.include_router(users.router)
api_router.include_router(utils.router)

# TOEIC Exam APIs
api_router.include_router(exams.router)

# Temporary old template API
api_router.include_router(items.router)

if settings.FASTAPI_ENV == "development":
    api_router.include_router(private.router)
