import logging
from typing import Literal

from s19s.config import RuntimeSettings
from s19s.embeddings import embed
from s19s.llm import extract_themes, label_edge
from s19s.models import Edge, Thought, ThoughtPublic
from s19s.store import GraphStore
from s19s.ws import ConnectionManager

logger = logging.getLogger(__name__)


async def process_thought(
    text: str,
    source: Literal["voice", "bulk_import"],
    store: GraphStore,
    ws: ConnectionManager,
    runtime: RuntimeSettings,
) -> None:
    text = text.strip()
    if not text:
        return

    thought = Thought(text=text, source=source)
    try:
        await store.save_capture(thought)

        themes = await extract_themes(text, runtime)
        thought.themes = themes
        embedding = await embed(text)
        thought.embedding = embedding

        candidates = await store.find_similar(
            embedding,
            runtime.similarity_threshold,
            runtime.top_k_candidates,
        )

        await store.add_node(thought)
        await ws.broadcast(
            "node_added",
            ThoughtPublic(
                id=thought.id,
                text=thought.text,
                created_at=thought.created_at,
                source=thought.source,
                themes=thought.themes,
            ).model_dump(mode="json"),
        )

        # Edges are written only after the new node exists in Kuzu.
        for candidate_id, score in candidates:
            candidate = await store.get_thought(candidate_id)
            if candidate is None:
                continue
            connection = await label_edge(
                candidate.text,
                candidate.themes,
                thought.text,
                thought.themes,
                runtime,
            )
            if not connection:
                continue
            edge = Edge(
                source_id=candidate.id,
                target_id=thought.id,
                relationship=connection,
                similarity=score,
            )
            await store.add_edge(edge)
            await ws.broadcast("edge_added", edge.model_dump(mode="json"))
    except ValueError:
        logger.exception("Graph write ordering error while processing thought")
    except Exception:
        logger.exception("Failed to process thought")
