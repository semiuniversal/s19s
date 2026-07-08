# S19S — StreamOfConsciousness

A personal tool for capturing rapid thoughts (voice or text) and surfacing deeper psychological/cognitive themes as a live-growing knowledge graph.

## Prerequisites

- Python 3.11+
- [uv](https://docs.astral.sh/uv/) for Python dependency management
- Node.js 18+
- A running [LiteLLM](https://docs.litellm.ai/) proxy server

## Setup

### Backend

```bash
cp backend/.env.example backend/.env
# Edit backend/.env with your LiteLLM base URL, API key, and default model
uv sync
uv run start
```

`start` automatically stops any process already listening on the configured port before launching.

Use a different port:

```bash
uv run start --port 9000
# or set PORT in backend/.env
```

On first run, `sentence-transformers` downloads the `all-MiniLM-L6-v2` embedding model (~80MB) to `~/.cache`.

### Frontend

```bash
cd frontend
cp .env.example .env   # set VITE_BACKEND_PORT to match backend PORT
npm install
npm run dev
```

Open **http://localhost:5173** for the UI. Port 8888 (or whatever `PORT` is in `backend/.env`) is the API only — hitting it directly in a browser returns JSON, not the app.

To serve the built UI from the backend instead, run `npm run build` in `frontend/` first; then `uv run start` will serve it at the API port.

## Storage

Data persists under `backend/data/` (configurable via `DATA_DIR`):

| Store | Technology | Purpose |
|---|---|---|
| Capture | SQLite (`capture.db`) | Raw thought log — text, source, themes, timestamps |
| Vectors | Chroma (`chroma/`) | Embedding storage and cosine-similarity search |
| Graph | Kuzu (`graph.kuzu/`) | Knowledge graph — thought nodes and labeled edges |

All three are wiped together via **Clear session** in Settings.

## Environment variables

| Variable | Description | Default |
|---|---|---|
| `LITELLM_BASE_URL` | LiteLLM proxy URL | `http://192.168.4.139:4000` |
| `LITELLM_API_KEY` | API key for LiteLLM | `sk-local-litellm` |
| `LITELLM_MODEL` | Default chat model | `qwen3.6-35b` |
| `PORT` | Backend server port | `8000` |
| `DATA_DIR` | Directory for SQLite, Chroma, and Kuzu files | `data` |
| `SIMILARITY_THRESHOLD` | Cosine similarity cutoff for edge candidates | `0.6` |
| `TOP_K_CANDIDATES` | Max candidates per thought | `3` |
| `BULK_IMPORT_DELAY_MS` | Delay between bulk-import thoughts | `400` |

## Usage

1. **Capture** — Type or use Chrome voice input, hit **Done** to commit each thought.
2. **Bulk import** — Expand the accordion, paste one thought per line, hit **Import**.
3. **Analysis** — Watch the force-directed graph and theme frequency table update live.
4. **Settings** — Change the LLM model, similarity threshold, or clear the session.

## API

| Endpoint | Method | Description |
|---|---|---|
| `/api/thoughts` | POST | Submit a single thought (202, async processing) |
| `/api/thoughts/bulk` | POST | Submit multi-line bulk import |
| `/api/graph` | GET | Full graph snapshot |
| `/api/themes/summary` | GET | Theme frequency table |
| `/api/settings` | GET/POST | Read/update runtime settings |
| `/api/models` | GET | List models from LiteLLM |
| `/api/settings/clear` | POST | Wipe in-memory session |
| `/ws/graph` | WebSocket | Live `node_added` / `edge_added` events |

See [doc/s19s.md](doc/s19s.md) for the full product brief.
