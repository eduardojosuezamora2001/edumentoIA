from fastapi.testclient import TestClient

from app.main import app


def test_institution_creation_preflight_allows_idempotency_header():
    with TestClient(app) as client:
        response = client.options(
            "/api/v1/organizations/00000000-0000-0000-0000-000000000001/institutions",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization,content-type,idempotency-key",
            },
        )
    assert response.status_code == 200
    assert "idempotency-key" in response.headers["access-control-allow-headers"].lower()


def test_untrusted_origin_cannot_preflight_or_write():
    headers = {"Origin": "https://other.example"}
    with TestClient(app) as client:
        preflight = client.options(
            "/api/v1/auth/password",
            headers={**headers, "Access-Control-Request-Method": "POST"},
        )
        response = client.post("/api/v1/profiles/me", headers=headers)
    assert preflight.status_code == 400
    assert response.status_code == 403
    assert "access-control-allow-origin" not in preflight.headers
    assert "access-control-allow-origin" not in response.headers


def test_cookie_mutation_requires_csrf_header_even_with_authorization_header():
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/profiles/me",
            headers={
                "Origin": "http://localhost:5173",
                "Authorization": "Bearer unused",
                "Cookie": "edumentor-session=unused",
            },
        )
    assert response.status_code == 403
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert response.headers["cache-control"] == "no-store"
