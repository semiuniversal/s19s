import asyncio
import logging

from s19s.config import get_data_dir, get_settings
from s19s.db.capture import CaptureStore
from s19s.db.graph import GraphDatabase
from s19s.db.themes import CanonicalThemeStore
from s19s.db.vectors import VectorStore
from s19s.llm import meta_analyze_themes
from s19s.models import Edge, GraphResponse, MetaTheme, ThemeSummary, Thought, ThoughtPublic

logger = logging.getLogger(__name__)


class GraphStore:
    def __init__(self) -> None:
        settings = get_settings()
        data_dir = get_data_dir()
        db_path = str(data_dir / "capture.db")
        self._capture = CaptureStore(db_path)
        self._canonical = CanonicalThemeStore(db_path, settings.theme_merge_threshold)
        self._vectors = VectorStore(str(data_dir / "chroma"))
        self._graph = GraphDatabase(str(data_dir / "graph.kuzu"))
        self._lock = asyncio.Lock()
        self._meta_cache_key = ""
        self._meta_cache: list[MetaTheme] = []

    async def connect(self) -> None:
        await self._capture.connect()
        await self._canonical.connect()
        await asyncio.to_thread(self._vectors.connect)
        await asyncio.to_thread(self._graph.connect)
        await self.sync_graph_from_capture()

    async def close(self) -> None:
        await self._capture.close()
        await self._canonical.close()
        self._vectors.close()
        self._graph.close()

    async def sync_graph_from_capture(self) -> None:
        """Backfill Kuzu nodes from capture so the graph matches the theme table."""
        thoughts = await self._capture.get_all_thoughts()
        for thought in thoughts:
            if not thought.themes:
                continue
            if await self._graph.has_node_async(thought.id):
                continue
            try:
                await self._graph.add_node_async(thought)
                if thought.embedding:
                    await self._vectors.upsert_async(
                        thought.id, thought.embedding, thought.text
                    )
                logger.info("Backfilled graph node for thought %s", thought.id)
            except Exception:
                logger.exception("Failed to backfill thought %s", thought.id)
        await self.backfill_shared_theme_edges()

    async def backfill_shared_theme_edges(self) -> None:
        """Create edges between thoughts that share a canonical theme."""
        thoughts = [t for t in await self._capture.get_all_thoughts() if t.themes]
        _, existing_edges = await self._graph.get_graph_async()
        existing_pairs = {
            tuple(sorted((e.source_id, e.target_id))) for e in existing_edges
        }

        for i, left in enumerate(thoughts):
            for right in thoughts[i + 1 :]:
                pair = tuple(sorted((left.id, right.id)))
                if pair in existing_pairs:
                    continue
                overlap = set(left.themes) & set(right.themes)
                if not overlap:
                    continue
                theme = next(iter(overlap))
                edge = Edge(
                    source_id=left.id,
                    target_id=right.id,
                    relationship=f"shared theme: {theme}",
                    similarity=0.75,
                )
                try:
                    await self.add_edge(edge)
                    existing_pairs.add(pair)
                except Exception:
                    logger.exception(
                        "Failed to backfill edge %s -> %s", left.id, right.id
                    )

    async def list_canonical_themes(self) -> list[str]:
        return await self._canonical.list_labels()

    async def resolve_themes(self, raw_themes: list[str]) -> list[str]:
        return await self._canonical.resolve_themes(raw_themes)

    async def save_capture(self, thought: Thought) -> Thought:
        async with self._lock:
            return await self._capture.save_thought(thought)

    async def discard_capture(self, thought_id: str) -> None:
        async with self._lock:
            await self._capture.delete_thought(thought_id)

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
            await self._graph.add_node_async(node)
            await self._capture.update_themes(node.id, node.themes)
            if node.embedding:
                await self._vectors.upsert_async(node.id, node.embedding, node.text)
            self._meta_cache_key = ""
            return node

    async def add_edge(self, edge: Edge) -> Edge:
        async with self._lock:
            await self._graph.add_edge_async(edge)
            return edge

    async def get_all(self) -> GraphResponse:
        thoughts = await self._capture.get_all_thoughts()
        processed = [t for t in thoughts if t.themes]
        node_ids = {t.id for t in processed}

        nodes = [
            ThoughtPublic(
                id=thought.id,
                text=thought.text,
                created_at=thought.created_at,
                source=thought.source,
                themes=thought.themes,
            )
            for thought in processed
        ]

        _, all_edges = await self._graph.get_graph_async()
        edges = [
            edge
            for edge in all_edges
            if edge.source_id in node_ids and edge.target_id in node_ids
        ]

        theme_summary = await self.get_theme_summary()
        mention_count = sum(item.count for item in theme_summary)

        return GraphResponse(
            nodes=nodes,
            edges=edges,
            thought_count=len(nodes),
            unique_theme_count=len(theme_summary),
            theme_mention_count=mention_count,
        )

    async def get_theme_summary(self) -> list[ThemeSummary]:
        return await self._capture.get_theme_summary()

    async def get_meta_themes(self, runtime) -> list[MetaTheme]:
        summary = await self.get_theme_summary()
        if len(summary) < 2:
            return []

        cache_key = "|".join(f"{item.theme}:{item.count}" for item in summary)
        if cache_key == self._meta_cache_key and self._meta_cache:
            return self._meta_cache

        meta = await meta_analyze_themes(summary, runtime)
        self._meta_cache_key = cache_key
        self._meta_cache = meta
        return meta

    async def clear(self) -> None:
        async with self._lock:
            await self._graph.clear_async()
            await self._vectors.clear_async()
            await self._canonical.clear()
            await self._capture.clear()
            self._meta_cache_key = ""
            self._meta_cache = []
