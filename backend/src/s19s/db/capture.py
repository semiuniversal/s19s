import json
import logging
from datetime import datetime

import aiosqlite

from s19s.models import ThemeSummary, Thought

logger = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS thoughts (
    id TEXT PRIMARY KEY,
    text TEXT NOT NULL,
    source TEXT NOT NULL,
    themes TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL
);
"""


class CaptureStore:
    def __init__(self, db_path: str) -> None:
        self._db_path = db_path
        self._db: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        self._db = await aiosqlite.connect(self._db_path)
        self._db.row_factory = aiosqlite.Row
        await self._db.executescript(SCHEMA)
        await self._db.commit()
        logger.info("SQLite capture store ready at %s", self._db_path)

    async def close(self) -> None:
        if self._db is not None:
            await self._db.close()
            self._db = None

    async def save_thought(self, thought: Thought) -> Thought:
        assert self._db is not None
        await self._db.execute(
            """
            INSERT INTO thoughts (id, text, source, themes, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                thought.id,
                thought.text,
                thought.source,
                json.dumps(thought.themes),
                thought.created_at.isoformat(),
            ),
        )
        await self._db.commit()
        return thought

    async def update_themes(self, thought_id: str, themes: list[str]) -> None:
        assert self._db is not None
        await self._db.execute(
            "UPDATE thoughts SET themes = ? WHERE id = ?",
            (json.dumps(themes), thought_id),
        )
        await self._db.commit()

    async def get_thought(self, thought_id: str) -> Thought | None:
        assert self._db is not None
        cursor = await self._db.execute(
            "SELECT id, text, source, themes, created_at FROM thoughts WHERE id = ?",
            (thought_id,),
        )
        row = await cursor.fetchone()
        if row is None:
            return None
        return _row_to_thought(row)

    async def get_all_thoughts(self) -> list[Thought]:
        assert self._db is not None
        cursor = await self._db.execute(
            "SELECT id, text, source, themes, created_at FROM thoughts ORDER BY created_at"
        )
        rows = await cursor.fetchall()
        return [_row_to_thought(row) for row in rows]

    async def get_theme_summary(self) -> list[ThemeSummary]:
        thoughts = await self.get_all_thoughts()
        counts: dict[str, int] = {}
        for thought in thoughts:
            for theme in thought.themes:
                counts[theme] = counts.get(theme, 0) + 1
        return [
            ThemeSummary(theme=theme, count=count)
            for theme, count in sorted(counts.items(), key=lambda item: item[1], reverse=True)
        ]

    async def delete_thought(self, thought_id: str) -> None:
        assert self._db is not None
        await self._db.execute("DELETE FROM thoughts WHERE id = ?", (thought_id,))
        await self._db.commit()

    async def clear(self) -> None:
        assert self._db is not None
        await self._db.execute("DELETE FROM thoughts")
        await self._db.commit()


def _row_to_thought(row: aiosqlite.Row) -> Thought:
    themes = json.loads(row["themes"])
    created_at = datetime.fromisoformat(row["created_at"])
    return Thought(
        id=row["id"],
        text=row["text"],
        source=row["source"],
        themes=themes,
        created_at=created_at,
    )
