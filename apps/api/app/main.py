from contextlib import asynccontextmanager
from time import perf_counter

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import RequestResponseEndpoint

from app.academic.catalog_router import router as academic_catalog_router
from app.academic.router import router as academic_router
from app.attendance.router import router as attendance_router
from app.classroom.router import router as classroom_router
from app.classroom.storage import bind_storage_client
from app.core.config import get_settings
from app.documents_rag.router import router as curriculum_router
from app.gradebook import models as gradebook_models  # noqa: F401
from app.gradebook.router import router as gradebook_router
from app.health.router import router as health_router
from app.identity_access.account import router as account_router
from app.identity_access.browser import browser_origin, cookie_name
from app.identity_access.browser import router as browser_router
from app.insights.router import router as insights_router
from app.reports.router import router as reports_router
from app.students import models as student_models  # noqa: F401
from app.students.enrollment_admission import router as enrollment_admission_router
from app.students.router import router as students_router
from app.tenancy.mep_teacher_onboarding import router as mep_teacher_onboarding_router
from app.tenancy.router import router as tenancy_router
from app.tenancy.territorial_router import router as territorial_router


@asynccontextmanager
async def lifespan(api: FastAPI):
    async with httpx.AsyncClient(timeout=15) as client:
        api.state.classroom_storage_client = client
        yield


def create_app() -> FastAPI:
    settings = get_settings()
    api = FastAPI(title="EduMentor AI API", lifespan=lifespan)

    @api.exception_handler(RequestValidationError)
    async def redact_auth_validation(request: Request, exc: RequestValidationError):
        if request.url.path.startswith("/api/v1/auth/"):
            return JSONResponse(
                {"detail": "Invalid authentication input"}, status_code=422
            )
        if request.url.path.endswith("/in-person-enrollments"):
            return JSONResponse(
                {
                    "detail": [
                        {"loc": issue["loc"], "type": issue["type"]}
                        for issue in exc.errors()
                    ]
                },
                status_code=422,
            )
        if request.url.path.endswith("/temporary-teachers"):
            return JSONResponse(
                {
                    "detail": [
                        {"loc": issue["loc"], "type": issue["type"]}
                        for issue in exc.errors()
                    ]
                },
                status_code=422,
            )
        return await request_validation_exception_handler(request, exc)

    @api.middleware("http")
    async def protect_api_requests(
        request: Request, call_next: RequestResponseEndpoint
    ):
        path = request.url.path
        if not path.startswith("/api/v1/"):
            return await call_next(request)

        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            try:
                if path.startswith("/api/v1/auth/") or cookie_name() in request.cookies:
                    browser_origin(request)
                elif any(
                    origin not in settings.cors_origins
                    for origin in request.headers.getlist("origin")
                ):
                    raise HTTPException(403, "Origin not allowed")
            except HTTPException as exc:
                return JSONResponse(
                    {"detail": exc.detail},
                    status_code=exc.status_code,
                    headers={"Cache-Control": "no-store"},
                )

        start = perf_counter()
        with bind_storage_client(
            getattr(request.app.state, "classroom_storage_client", None)
        ):
            response = await call_next(request)
        response.headers["Server-Timing"] = (
            f"app;dur={(perf_counter() - start) * 1000:.1f}"
        )
        response.headers["Cache-Control"] = "no-store"
        return response

    api.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "Idempotency-Key",
            "X-EduMentor-Request",
            "X-EduMentor-User",
        ],
        expose_headers=["X-Total-Count"],
        allow_credentials=True,
    )

    api.include_router(browser_router)
    api.include_router(health_router)
    api.include_router(tenancy_router)
    api.include_router(mep_teacher_onboarding_router)
    api.include_router(account_router)
    api.include_router(territorial_router)
    api.include_router(academic_router)
    api.include_router(academic_catalog_router)
    api.include_router(classroom_router)
    api.include_router(curriculum_router)
    api.include_router(students_router)
    api.include_router(enrollment_admission_router)
    api.include_router(attendance_router)
    api.include_router(gradebook_router)
    api.include_router(reports_router)
    api.include_router(insights_router)
    return api


app = create_app()
