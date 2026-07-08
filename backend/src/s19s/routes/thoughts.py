import asyncio
import logging

from fastapi import APIRouter, BackgroundTasks, Request

from s19s.models import BulkThoughtCreate, ThoughtCreate
from s19s.pipeline import process_thought

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/thoughts", tags=["thoughts"])


@router.post("", status_code=202)
async def create_thought(
    body: ThoughtCreate,
    request: Request,
    background_tasks: BackgroundTasks,
) -> dict:
    background_tasks.add_task(
        process_thought,
        body.text,
        body.source,
        request.app.state.store,
        request.app.state.ws,
        request.app.state.runtime,
    )
    return {"status": "accepted"}


@router.post("/bulk", status_code=202)
async def create_bulk_thoughts(body: BulkThoughtCreate, request: Request) -> dict:
    lines = [line.strip() for line in body.text.split("\n") if line.strip()]
    delay_s = request.app.state.settings.bulk_import_delay_ms / 1000

    async def process_bulk() -> None:
        for line in lines:
            await process_thought(
                line,
                "bulk_import",
                request.app.state.store,
                request.app.state.ws,
                request.app.state.runtime,
            )
            if delay_s > 0:
                await asyncio.sleep(delay_s)

    asyncio.create_task(process_bulk())
    return {"status": "accepted", "count": len(lines)}
