import asyncio
import uuid
from types import SimpleNamespace

import httpx
import pytest
from fastapi import HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials

from app.identity_access import auth


def test_supabase_user_validation(monkeypatch):
    user_id = uuid.uuid4()
    requested = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(request)
        if request.headers["authorization"] != "Bearer valid-token":
            return httpx.Response(401)
        return httpx.Response(
            200,
            json={
                "id": str(user_id),
                "email": "teacher@example.test",
                "email_confirmed_at": "2026-01-01T00:00:00Z",
            },
        )

    original_client = httpx.AsyncClient
    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(
        auth,
        "get_settings",
        lambda: SimpleNamespace(
            app_env="local",
            supabase_url="https://project.supabase.co",
            supabase_publishable_key="public-test-key",
        ),
    )
    monkeypatch.setattr(
        auth.httpx,
        "AsyncClient",
        lambda **kwargs: original_client(transport=transport, **kwargs),
    )

    request = Request({"type": "http", "method": "GET", "headers": []})
    credentials = HTTPAuthorizationCredentials(
        scheme="Bearer", credentials="valid-token"
    )
    user = asyncio.run(auth.current_user(credentials, request))
    assert user.id == user_id
    assert user.email_verified is True
    assert requested[0].url.path == "/auth/v1/user"
    assert requested[0].headers["apikey"] == "public-test-key"

    invalid = HTTPAuthorizationCredentials(scheme="Bearer", credentials="invalid-token")
    with pytest.raises(HTTPException) as error:
        asyncio.run(auth.current_user(invalid, request))
    assert error.value.status_code == 401


def test_browser_cookie_and_csrf(monkeypatch):
    from fastapi.testclient import TestClient

    from app.identity_access import browser
    from app.main import app

    async def fake_auth(path, payload):
        assert path == "token?grant_type=password"
        return {"access_token": "never-return-this-token"}

    async def fake_session(request, response, payload):
        assert payload["access_token"] == "never-return-this-token"
        response.set_cookie(browser.cookie_name(), "a" * 43, **browser.cookie_options())

    monkeypatch.setattr(browser, "auth_request", fake_auth)
    monkeypatch.setattr(browser, "open_session", fake_session)
    with TestClient(app) as client:
        body = {"email": "test@example.test", "password": "synthetic"}
        path = "/api/v1/auth/password"
        assert client.post(path, json=body).status_code == 403
        assert (
            client.post(
                path,
                json=body,
                headers={"Origin": "https://other.example", "X-EduMentor-Request": "1"},
            ).status_code
            == 403
        )
        response = client.post(
            path,
            json=body,
            headers={"Origin": "http://localhost:5173", "X-EduMentor-Request": "1"},
        )
        assert response.status_code == 204
        assert response.content == b""
        assert response.headers["cache-control"] == "no-store"
        assert "httponly" in response.headers["set-cookie"].lower()
        assert "samesite=strict" in response.headers["set-cookie"].lower()
        assert client.post("/api/v1/profiles/me").status_code == 403


def test_production_cookie_has_host_prefix_and_secure(monkeypatch):
    from app.identity_access import browser

    monkeypatch.setattr(
        browser, "get_settings", lambda: SimpleNamespace(app_env="production")
    )
    assert browser.cookie_name() == "__Host-edumentor-session"
    assert browser.cookie_options()["secure"] is True
