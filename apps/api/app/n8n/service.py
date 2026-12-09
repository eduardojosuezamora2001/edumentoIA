from typing import Any

import httpx


class N8nUnavailableError(Exception):
    """Raised when the n8n webhook is not configured or cannot answer."""


class N8nGateway:
    """Calls the n8n webhooks that expose the simple demo flows."""

    def __init__(
        self,
        base_url: str | None,
        transport: httpx.AsyncBaseTransport | None = None,
        timeout_seconds: float = 10,
    ) -> None:
        self._base_url = base_url.rstrip("/") if base_url else None
        self._transport = transport
        self._timeout_seconds = timeout_seconds

    async def get_json(self, webhook_path: str) -> dict[str, Any]:
        if self._base_url is None:
            raise N8nUnavailableError("N8N_WEBHOOK_BASE_URL is not configured")
        try:
            async with httpx.AsyncClient(
                transport=self._transport, timeout=self._timeout_seconds
            ) as client:
                response = await client.get(f"{self._base_url}/{webhook_path}")
                response.raise_for_status()
                data = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise N8nUnavailableError("n8n webhook request failed") from exc
        if not isinstance(data, dict):
            raise N8nUnavailableError("n8n webhook returned an unexpected payload")
        return data
