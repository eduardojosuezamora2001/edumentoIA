from fastapi import APIRouter

from app.classroom.routes import (
    activities,
    attempts,
    groups,
    media,
    questions,
    submissions,
)

router = APIRouter(prefix="/api/v1/institutions/{institution_id}", tags=["classroom"])
router.include_router(groups.router)
router.include_router(activities.router)
router.include_router(questions.router)
router.include_router(attempts.router)
router.include_router(submissions.router)
router.include_router(media.router)
