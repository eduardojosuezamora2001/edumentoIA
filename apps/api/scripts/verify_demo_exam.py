"""Run a synthetic teacher/student exam through real Supabase Auth and FastAPI.

Creates one small published exam and one released attempt in each DEMO center.
Reads the shared temporary password interactively; never prints tokens or answers.
"""

import getpass
from datetime import UTC, datetime, timedelta

import httpx
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app

CASES = (
    (
        "Colegio",
        "fc873e9b-1694-f3f5-a074-6176d1556782",
        "0685049a-a7d1-e99c-f29b-64e2be327637",
        "3f547801-1ddc-c6b1-664c-bd2fe937c5c8",
        "student-college@edumentor.example.test",
    ),
    (
        "Escuela",
        "3c728604-99ca-880b-105c-fbfa6ecdbeb0",
        "fa8f7bbd-e14c-6f47-dc70-fbd65993826d",
        "0fe7e3d6-d72b-c6db-8416-a054d5585e7c",
        "student-school@edumentor.example.test",
    ),
)


def checked(response, expected=200):
    if response.status_code != expected:
        raise RuntimeError(f"HTTP {response.status_code}: {response.text[:300]}")
    return response.json()


def main() -> None:
    settings = get_settings()
    if (
        settings.app_env != "local"
        or not settings.supabase_url
        or not settings.supabase_publishable_key
    ):
        raise RuntimeError(
            "This verification requires local mode and Supabase Auth configuration"
        )
    password = getpass.getpass("Temporary demo password: ")
    with httpx.Client(timeout=15) as auth:

        def token(email: str) -> str:
            result = checked(
                auth.post(
                    f"{settings.supabase_url}/auth/v1/token?grant_type=password",
                    headers={"apikey": settings.supabase_publishable_key},
                    json={"email": email, "password": password},
                )
            )
            return result["access_token"]

        teacher_token = token("teacher@edumentor.example.test")
        student_tokens = {email: token(email) for *_, email in CASES}

    with TestClient(app) as api:

        def headers(value: str) -> dict[str, str]:
            return {"Authorization": f"Bearer {value}"}

        for center, institution, group, subject, student_email in CASES:
            base = f"/api/v1/institutions/{institution}"
            teacher = headers(teacher_token)
            student = headers(student_tokens[student_email])
            question = checked(
                api.post(
                    f"{base}/classrooms/{group}/questions",
                    headers=teacher,
                    json={
                        "kind": "single",
                        "prompt": f"Pregunta DEMO de {center}",
                        "options": [
                            {"id": "a", "text": "Respuesta DEMO"},
                            {"id": "b", "text": "Otra respuesta"},
                        ],
                        "expected": ["a"],
                        "points": "1",
                        "subject_id": subject,
                        "state": "approved",
                    },
                ),
                201,
            )
            now = datetime.now(UTC)
            activity = checked(
                api.post(
                    f"{base}/classrooms/{group}/activities",
                    headers=teacher,
                    json={
                        "title": f"Examen DEMO E2E {center} {now:%Y%m%d%H%M%S}",
                        "kind": "exam",
                        "opens_at": (now - timedelta(minutes=5)).isoformat(),
                        "closes_at": (now + timedelta(days=1)).isoformat(),
                        "points": "1",
                        "max_attempts": 2,
                        "questions": [{"question_id": question["id"], "points": "1"}],
                    },
                ),
                201,
            )
            checked(
                api.post(f"{base}/activities/{activity['id']}/publish", headers=teacher)
            )
            visible = checked(
                api.get(f"{base}/classrooms/{group}/activities", headers=student)
            )
            if activity["id"] not in {item["id"] for item in visible}:
                raise RuntimeError("Published exam not visible to student")
            attempt = checked(
                api.post(
                    f"{base}/activities/{activity['id']}/attempts", headers=student
                )
            )
            answer = {question["id"]: "a"}
            saved = checked(
                api.put(
                    f"{base}/attempts/{attempt['id']}/answers",
                    headers=student,
                    json={"revision": attempt["revision"], "answers": answer},
                )
            )
            submitted = checked(
                api.post(
                    f"{base}/attempts/{attempt['id']}/submit",
                    headers=student,
                    json={"revision": saved["revision"], "answers": answer},
                )
            )
            if submitted["status"] != "graded":
                raise RuntimeError("Objective exam was not graded")
            released = checked(
                api.post(f"{base}/attempts/{attempt['id']}/release", headers=teacher)
            )
            result = checked(
                api.get(f"{base}/attempts/{attempt['id']}", headers=student)
            )
            if released["status"] != "released" or result["status"] != "released":
                raise RuntimeError("Student cannot read released result")
            other_email = next(email for *_, email in CASES if email != student_email)
            denied = api.get(
                f"{base}/attempts/{attempt['id']}",
                headers=headers(student_tokens[other_email]),
            )
            if denied.status_code not in (403, 404):
                raise RuntimeError(
                    f"Cross-institution student read returned HTTP {denied.status_code}"
                )
            print(
                f"{center}: exam {activity['id']}, attempt {attempt['id']}, "
                "result released, cross-institution read denied"
            )


if __name__ == "__main__":
    main()
