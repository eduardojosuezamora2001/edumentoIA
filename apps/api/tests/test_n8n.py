import httpx
from fastapi.testclient import TestClient

from app.main import app
from app.n8n.router import get_n8n_gateway
from app.n8n.service import N8nGateway

FLOW_RESPONSES = {
    "/webhook/fecha-hora": {"fecha": "2026-12-09", "hora": "10:00:00"},
    "/webhook/presidente-cr": {"nombre": "Laura Fernández Delgado"},
    "/webhook/estado": {"mensaje": "El flujo de n8n funciona"},
}


def _client(
    transport: httpx.AsyncBaseTransport | None, base_url: str | None
) -> TestClient:
    app.dependency_overrides[get_n8n_gateway] = lambda: N8nGateway(
        base_url, transport=transport
    )
    return TestClient(app)


def teardown_function() -> None:
    app.dependency_overrides.pop(get_n8n_gateway, None)


def test_n8n_returns_data_from_all_three_flows() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=FLOW_RESPONSES[request.url.path])

    client = _client(httpx.MockTransport(handler), "http://n8n.test/webhook/")

    response = client.get("/n8n")

    assert response.status_code == 200
    assert response.json() == {
        "fecha_hora": FLOW_RESPONSES["/webhook/fecha-hora"],
        "presidente_cr": FLOW_RESPONSES["/webhook/presidente-cr"],
        "estado": FLOW_RESPONSES["/webhook/estado"],
    }


def test_n8n_returns_502_when_any_flow_fails() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/webhook/estado":
            return httpx.Response(500)
        return httpx.Response(200, json={})

    client = _client(httpx.MockTransport(handler), "http://n8n.test/webhook")
    assert client.get("/n8n").status_code == 502


def test_n8n_returns_502_when_not_configured() -> None:
    client = _client(None, None)
    assert client.get("/n8n").status_code == 502
