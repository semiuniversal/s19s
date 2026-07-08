import asyncio
import json
import logging
import threading
from collections.abc import Callable
from datetime import datetime
from typing import TypeVar

import kuzu

from s19s.models import Edge, Thought

logger = logging.getLogger(__name__)

T = TypeVar("T")


class GraphDatabase:
    """Kuzu wrapper with serialized, per-transaction open/close.

    Kuzu is sensitive to concurrent access and connection lifecycle. Every operation
    opens a fresh Database + Connection, runs inside a process-wide lock, and tears
    both down before returning. Writes always create nodes before edges.
    """

    def __init__(self, db_path: str) -> None:
        self._db_path = db_path
        self._lock = threading.Lock()
        self._schema_ready = False

    def connect(self) -> None:
        self._run_transaction(self._ensure_schema)
        logger.info("Kuzu graph database ready at %s", self._db_path)

    def close(self) -> None:
        # Connections are not kept open between transactions.
        pass

    def _ensure_schema(self, conn: kuzu.Connection) -> None:
        if self._schema_ready:
            return
        conn.execute(
            """
            CREATE NODE TABLE IF NOT EXISTS Thought(
                id STRING,
                text STRING,
                source STRING,
                themes STRING,
                created_at STRING,
                PRIMARY KEY(id)
            )
            """
        )
        conn.execute(
            """
            CREATE REL TABLE IF NOT EXISTS CONNECTED_TO(
                FROM Thought TO Thought,
                relationship STRING,
                similarity DOUBLE,
                edge_id STRING
            )
            """
        )
        self._schema_ready = True

    def _run_transaction(self, fn: Callable[[kuzu.Connection], T]) -> T:
        with self._lock:
            db: kuzu.Database | None = None
            conn: kuzu.Connection | None = None
            try:
                db = kuzu.Database(self._db_path)
                conn = kuzu.Connection(db)
                if not self._schema_ready:
                    self._ensure_schema(conn)
                return fn(conn)
            finally:
                conn = None
                db = None

    def has_node(self, thought_id: str) -> bool:
        def _read(conn: kuzu.Connection) -> bool:
            result = conn.execute(
                "MATCH (t:Thought {id: $id}) RETURN t.id",
                {"id": thought_id},
            )
            return result.has_next()

        return self._run_transaction(_read)

    async def has_node_async(self, thought_id: str) -> bool:
        return await asyncio.to_thread(self.has_node, thought_id)

    def add_node(self, thought: Thought) -> None:
        def _write(conn: kuzu.Connection) -> None:
            conn.execute(
                """
                MERGE (t:Thought {id: $id})
                SET t.text = $text,
                    t.source = $source,
                    t.themes = $themes,
                    t.created_at = $created_at
                """,
                {
                    "id": thought.id,
                    "text": thought.text,
                    "source": thought.source,
                    "themes": json.dumps(thought.themes),
                    "created_at": thought.created_at.isoformat(),
                },
            )

        self._run_transaction(_write)

    def add_edge(self, edge: Edge) -> None:
        def _write(conn: kuzu.Connection) -> None:
            # Nodes must exist before an edge is written (source first, then target).
            source = conn.execute(
                "MATCH (t:Thought {id: $id}) RETURN t.id",
                {"id": edge.source_id},
            )
            if not source.has_next():
                raise ValueError(f"Source thought {edge.source_id} not found in graph")

            target = conn.execute(
                "MATCH (t:Thought {id: $id}) RETURN t.id",
                {"id": edge.target_id},
            )
            if not target.has_next():
                raise ValueError(f"Target thought {edge.target_id} not found in graph")

            conn.execute(
                """
                MATCH (a:Thought {id: $source_id}), (b:Thought {id: $target_id})
                CREATE (a)-[:CONNECTED_TO {
                    relationship: $relationship,
                    similarity: $similarity,
                    edge_id: $edge_id
                }]->(b)
                """,
                {
                    "source_id": edge.source_id,
                    "target_id": edge.target_id,
                    "relationship": edge.relationship,
                    "similarity": edge.similarity,
                    "edge_id": edge.id,
                },
            )

        self._run_transaction(_write)

    def get_graph(self) -> tuple[list[Thought], list[Edge]]:
        def _read(conn: kuzu.Connection) -> tuple[list[Thought], list[Edge]]:
            thoughts: list[Thought] = []
            node_result = conn.execute(
                "MATCH (t:Thought) RETURN t.id, t.text, t.source, t.themes, t.created_at"
            )
            while node_result.has_next():
                row = node_result.get_next()
                thoughts.append(
                    Thought(
                        id=row[0],
                        text=row[1],
                        source=row[2],
                        themes=json.loads(row[3]),
                        created_at=datetime.fromisoformat(row[4]),
                    )
                )

            edges: list[Edge] = []
            edge_result = conn.execute(
                """
                MATCH (a:Thought)-[r:CONNECTED_TO]->(b:Thought)
                RETURN r.edge_id, a.id, b.id, r.relationship, r.similarity
                """
            )
            while edge_result.has_next():
                row = edge_result.get_next()
                edges.append(
                    Edge(
                        id=row[0],
                        source_id=row[1],
                        target_id=row[2],
                        relationship=row[3],
                        similarity=float(row[4]),
                    )
                )
            return thoughts, edges

        return self._run_transaction(_read)

    def clear(self) -> None:
        def _clear(conn: kuzu.Connection) -> None:
            # Edges must be removed before nodes.
            conn.execute("MATCH ()-[r:CONNECTED_TO]->() DELETE r")
            conn.execute("MATCH (t:Thought) DELETE t")

        self._run_transaction(_clear)

    async def add_node_async(self, thought: Thought) -> None:
        await asyncio.to_thread(self.add_node, thought)

    async def add_edge_async(self, edge: Edge) -> None:
        await asyncio.to_thread(self.add_edge, edge)

    async def get_graph_async(self) -> tuple[list[Thought], list[Edge]]:
        return await asyncio.to_thread(self.get_graph)

    async def clear_async(self) -> None:
        await asyncio.to_thread(self.clear)
