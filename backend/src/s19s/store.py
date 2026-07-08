import asyncio
import logging

from s19s.config import get_data_dir
from s19s.db.capture import CaptureStore
from s19s.db.graph import GraphDatabase
from s19s.db.vectors import VectorStore
from s19s.models import Edge, GraphResponse, ThemeSummary, Thought, ThoughtPublic

logger = logging.getLogger(__name__)


class GraphStore:
    def __init__(self) -> None:
        data_dir = get_data_dir()
        self._capture = CaptureStore(str(data_dir / "capture.db"))
        self._vectors = VectorStore(str(data_dir / "chroma"))
        self._graph = GraphDatabase(str(data_dir / "graph.kuzu"))
        self._lock = asyncio.Lock()

    async def connect(self) -> None:
        await self._capture.connect()
        await asyncio.to_thread(self._vectors.connect)
        await asyncio.to_thread(self._graph.connect)

    async def close(self) -> None:
        await self._capture.close()
        self._vectors.close()
        self._graph.close()

    async def save_capture(self, thought: Thought) -> Thought:
        async with self._lock:
            return await self._capture.save_thought(thought)

    async def get_thought(self, thought_id: str) -> Thought | None:
        return await self._capture.get_thought(thought_id)

    async def find_similar(
        self,
        embedding: list[float],
        threshold: float,
        top_k: int,
    ) -> list[tuple[str, float]]:
        return await self._vectors.find_similar_async(embedding, threshold, top_k)

    async def add_node(self, node: Thought) -> Thought:
        async with self._lock:
            # 1. Capture log (SQLite)
            await self._capture.update_themes(node.id, node.themes)
            # 2. Graph node (Kuzu) — must exist before any edges reference it
            await self._graph.add_node_async(node)
            # 3. Vector index (Chroma) — after graph node is durable
            if node.embedding:
                await self._vectors.upsert_async(node.id, node.embedding, node.text)
            return node

    async def add_edge(self, edge: Edge) -> Edge:
        async with self._lock:
            await self._graph.add_edge_async(edge)
            return edge

    async def get_all(self) -> GraphResponse:
        thoughts, edges = await self._graph.get_graph_async()
        nodes = [
            ThoughtPublic(
                id=thought.id,
                text=thought.text,
                created_at=thought.created_at,
                source=thought.source,
                themes=thought.themes,
            )
            for thought in thoughts
        ]
        return GraphResponse(nodes=nodes, edges=edges)

    async def get_theme_summary(self) -> list[ThemeSummary]:
        return await self._capture.get_theme_summary()

    async def clear(self) -> None:
        async with self._lock:
            # Edges before nodes inside Kuzu; wipe vectors and capture after graph.
            await self._graph.clear_async()
            await self._vectors.clear_async()
            await self._capture.clear()
