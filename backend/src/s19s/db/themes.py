import json
import logging

import aiosqlite

from s19s.embeddings import embed
from s19s.similarity import cosine_similarity

logger = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS canonical_themes (
    label TEXT PRIMARY KEY,
    embedding TEXT NOT NULL
);
"""


class CanonicalThemeStore:
    def __init__(self, db_path: str, merge_threshold: float) -> None:
        self._db_path = db_path
        self._merge_threshold = merge_threshold
        self._db: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        self._db = await aiosqlite.connect(self._db_path)
        await self._db.executescript(SCHEMA)
        await self._db.commit()

    async def close(self) -> None:
        if self._db is not None:
            await self._db.close()
            self._db = None

    async def list_labels(self) -> list[str]:
        assert self._db is not None
        cursor = await self._db.execute(
            "SELECT label FROM canonical_themes ORDER BY label"
        )
        rows = await cursor.fetchall()
        return [row[0] for row in rows]

    async def resolve_themes(self, raw_themes: list[str]) -> list[str]:
        resolved: list[str] = []
        for raw in raw_themes:
            label = raw.strip()
            if not label:
                continue
            canonical = await self._resolve_one(label)
            if canonical not in resolved:
                resolved.append(canonical)
        return resolved[:2]

    async def _resolve_one(self, raw: str) -> str:
        embedding = await embed(raw)
        best_label: str | None = None
        best_score = -1.0

        for label, stored_embedding in await self._all_embeddings():
            score = cosine_similarity(embedding, stored_embedding)
            if score > best_score:
                best_score = score
                best_label = label

        if best_label is not None and best_score >= self._merge_threshold:
            return best_label

        await self._insert(raw, embedding)
        return raw

    async def _all_embeddings(self) -> list[tuple[str, list[float]]]:
        assert self._db is not None
        cursor = await self._db.execute("SELECT label, embedding FROM canonical_themes")
        rows = await cursor.fetchall()
        return [(row[0], json.loads(row[1])) for row in rows]

    async def _insert(self, label: str, embedding: list[float]) -> None:
        assert self._db is not None
        await self._db.execute(
            "INSERT OR IGNORE INTO canonical_themes (label, embedding) VALUES (?, ?)",
            (label, json.dumps(embedding)),
        )
        await self._db.commit()

    async def clear(self) -> None:
        assert self._db is not None
        await self._db.execute("DELETE FROM canonical_themes")
        await self._db.commit()
