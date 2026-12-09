import asyncio
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException

from app.core.config import get_settings
from app.n8n.service import N8nGateway, N8nUnavailableError

router = APIRouter(tags=["n8n"])

FLOW_PATHS = {
    "fecha_hora": "fecha-hora",
    "presidente_cr": "presidente-cr",
    "estado": "estado",
}


def get_n8n_gateway() -> N8nGateway:
    return N8nGateway(get_settings().n8n_webhook_base_url)


Gateway = Annotated[N8nGateway, Depends(get_n8n_gateway)]


@router.get("/n8n")
async def n8n_flows(gateway: Gateway) -> dict[str, Any]:
    try:
        results = await asyncio.gather(
            *(gateway.get_json(path) for path in FLOW_PATHS.values())
        )
    except N8nUnavailableError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return dict(zip(FLOW_PATHS.keys(), results, strict=True))
