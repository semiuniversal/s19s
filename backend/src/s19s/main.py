import argparse
import json
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from s19s.config import RuntimeSettings, get_settings
from s19s.embeddings import load_model
from s19s.port import kill_process_on_port
from s19s.routes import graph, settings, thoughts
from s19s.store import GraphStore
from s19s.ws import ConnectionManager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

FRONTEND_DIST = Path(__file__).resolve().parents[3] / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings_obj = get_settings()
    app.state.settings = settings_obj
    store = GraphStore()
    await store.connect()
    app.state.store = store
    app.state.ws = ConnectionManager()
    app.state.runtime = RuntimeSettings(settings_obj)
    logger.info("Loading embedding model...")
    load_model()
    logger.info("Embedding model loaded")
    yield
    await store.close()


app = FastAPI(title="S19S", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(thoughts.router)
app.include_router(graph.router)
app.include_router(settings.router)


@app.websocket("/ws/graph")
async def websocket_graph(websocket: WebSocket):
    ws: ConnectionManager = websocket.app.state.ws
    store: GraphStore = websocket.app.state.store
    await ws.connect(websocket)
    try:
        graph_data = await store.get_all()
        await websocket.send_text(
            json.dumps(
                {
                    "type": "snapshot",
                    "payload": graph_data.model_dump(mode="json"),
                }
            )
        )
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws.disconnect(websocket)
    except Exception:
        logger.exception("WebSocket error")
        ws.disconnect(websocket)


def _mount_frontend(app: FastAPI) -> None:
    if FRONTEND_DIST.is_dir() and (FRONTEND_DIST / "index.html").exists():
        app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
        return

    @app.get("/")
    async def root() -> JSONResponse:
        return JSONResponse(
            {
                "message": "S19S API is running. This port serves the backend only.",
                "ui": "Run `npm run dev` in frontend/ and open http://localhost:5173",
                "docs": "/docs",
            }
        )


_mount_frontend(app)

DEFAULT_FRONTEND_DEV_PORT = 5173


def _print_startup_banner(api_port: int) -> None:
    has_built_ui = (FRONTEND_DIST / "index.html").exists()
    if has_built_ui:
        ui_url = f"http://localhost:{api_port}"
        print(
            f"\n{'=' * 52}\n"
            f"  S19S is ready — open in your browser:\n\n"
            f"    {ui_url}\n"
            f"{'=' * 52}\n",
            flush=True,
        )
        return

    ui_url = f"http://localhost:{DEFAULT_FRONTEND_DEV_PORT}"
    print(
        f"\n{'=' * 52}\n"
        f"  S19S API ready on port {api_port}\n\n"
        f"  Open in your browser:\n\n"
        f"    {ui_url}\n\n"
        f"  Start the UI first (separate terminal):\n"
        f"    cd frontend && npm run dev\n"
        f"{'=' * 52}\n",
        flush=True,
    )


def run() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(description="Start the S19S backend server")
    parser.add_argument(
        "--port",
        "-p",
        type=int,
        default=settings.port,
        help="Port to listen on (default: PORT from .env, or 8000)",
    )
    parser.add_argument(
        "--host",
        type=str,
        default=os.environ.get("HOST", "0.0.0.0"),
        help="Host to bind to (default: 0.0.0.0, or HOST env var)",
    )
    parser.add_argument(
        "--reload",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable auto-reload (default: true)",
    )
    args = parser.parse_args()

    kill_process_on_port(args.port)
    _print_startup_banner(args.port)

    uvicorn.run(
        "s19s.main:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
    )


if __name__ == "__main__":
    run()
