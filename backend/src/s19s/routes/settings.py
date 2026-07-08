import logging

import httpx
from fastapi import APIRouter, HTTPException, Request

from s19s.config import get_settings
from s19s.models import SettingsResponse, SettingsUpdate

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["settings"])


@router.get("/settings", response_model=SettingsResponse)
async def get_runtime_settings(request: Request) -> SettingsResponse:
    runtime = request.app.state.runtime
    return SettingsResponse(**runtime.to_dict())


@router.post("/settings", response_model=SettingsResponse)
async def update_runtime_settings(
    body: SettingsUpdate,
    request: Request,
) -> SettingsResponse:
    runtime = request.app.state.runtime
    if body.similarity_threshold is not None and not 0.0 <= body.similarity_threshold <= 1.0:
        raise HTTPException(status_code=400, detail="similarity_threshold must be between 0 and 1")
    if body.top_k_candidates is not None and body.top_k_candidates < 1:
        raise HTTPException(status_code=400, detail="top_k_candidates must be at least 1")
    runtime.update(**body.model_dump(exclude_none=True))
    return SettingsResponse(**runtime.to_dict())


@router.get("/models")
async def list_models() -> dict:
    settings = get_settings()
    url = settings.litellm_base_url.rstrip("/") + "/v1/models"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                url,
                headers={"Authorization": f"Bearer {settings.litellm_api_key}"},
            )
            response.raise_for_status()
            return response.json()
    except Exception as exc:
        logger.exception("Failed to fetch models from LiteLLM")
        raise HTTPException(status_code=502, detail=f"Could not reach LiteLLM: {exc}") from exc


@router.post("/settings/clear")
async def clear_session(request: Request) -> dict:
    await request.app.state.store.clear()
    await request.app.state.ws.broadcast("graph_cleared", {})
    return {"status": "cleared"}
