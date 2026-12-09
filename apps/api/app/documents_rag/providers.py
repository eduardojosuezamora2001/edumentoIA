import json
import math
from typing import Protocol
from urllib.parse import urlsplit

import httpx
from fastapi import HTTPException

from app.core.config import get_settings
from app.documents_rag.models import DIMENSIONS


class AIProvider(Protocol):
    async def embed(self, texts: list[str]) -> list[list[float]]: ...
    async def generate(self, system: str, user: str) -> tuple[dict, dict]: ...


class CompatibleProvider:
    """Real HTTP adapter for the configured OpenAI-compatible API; no fallback fake."""

    def __init__(self, *, structured_classification: bool = False):
        self.structured_classification = structured_classification

    async def request(self, path: str, body: dict) -> dict:
        settings = get_settings()
        embedding = path == "embeddings"
        base_url = (
            settings.ai_embedding_api_url or settings.ai_api_url
            if embedding
            else settings.ai_api_url
        )
        api_key = (
            settings.ai_embedding_api_key or settings.ai_api_key
            if embedding
            else settings.ai_api_key
        )
        if not base_url or not (
            settings.ai_embedding_model if embedding else settings.ai_chat_model
        ):
            raise HTTPException(503, "AI provider is not configured")
        headers = (
            {"Authorization": f"Bearer {api_key.get_secret_value()}"} if api_key else {}
        )
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                response = await client.post(
                    f"{base_url.rstrip('/')}/{path}",
                    headers=headers,
                    json=body,
                )
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise HTTPException(502, "AI provider request failed") from exc

    async def embed(self, texts: list[str]) -> list[list[float]]:
        response = await self.request(
            "embeddings",
            {
                "model": get_settings().ai_embedding_model,
                "input": texts,
                "dimensions": DIMENSIONS,
            },
        )
        try:
            vectors = [
                entry["embedding"]
                for entry in sorted(response["data"], key=lambda entry: entry["index"])
            ]
            if len(vectors) != len(texts) or any(
                len(vector) != DIMENSIONS
                or not all(math.isfinite(value) for value in vector)
                or not any(vector)
                for vector in vectors
            ):
                raise ValueError("Embedding dimensions or values do not match")
            return vectors
        except (KeyError, ValueError, TypeError) as exc:
            raise HTTPException(502, "Invalid embeddings from provider") from exc

    async def generate(self, system: str, user: str) -> tuple[dict, dict]:
        settings = get_settings()
        deepseek_classification = (
            self.structured_classification
            and urlsplit(settings.ai_api_url or "").hostname == "api.deepseek.com"
        )
        response = await self.request(
            "chat/completions",
            {
                "model": settings.ai_chat_model,
                **(
                    {"thinking": {"type": "disabled"}}
                    if deepseek_classification
                    else {}
                ),
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0,
                "max_tokens": 3500,
            },
        )
        try:
            return json.loads(
                response["choices"][0]["message"]["content"]
            ), response.get("usage", {})
        except (KeyError, IndexError, ValueError, TypeError) as exc:
            raise HTTPException(502, "Invalid JSON from AI provider") from exc


def get_provider(*, structured_classification: bool = False) -> AIProvider:
    return CompatibleProvider(structured_classification=structured_classification)
