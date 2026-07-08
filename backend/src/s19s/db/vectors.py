import asyncio
import logging

import chromadb

logger = logging.getLogger(__name__)

COLLECTION_NAME = "thoughts"


class VectorStore:
    def __init__(self, chroma_path: str) -> None:
        self._chroma_path = chroma_path
        self._client: chromadb.PersistentClient | None = None
        self._collection = None

    def connect(self) -> None:
        self._client = chromadb.PersistentClient(path=self._chroma_path)
        self._collection = self._client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info("Chroma vector store ready at %s", self._chroma_path)

    def close(self) -> None:
        self._client = None
        self._collection = None

    def upsert(self, thought_id: str, embedding: list[float], text: str) -> None:
        assert self._collection is not None
        self._collection.upsert(
            ids=[thought_id],
            embeddings=[embedding],
            metadatas=[{"text": text[:500]}],
        )

    def find_similar(
        self,
        embedding: list[float],
        threshold: float,
        top_k: int,
    ) -> list[tuple[str, float]]:
        assert self._collection is not None
        if self._collection.count() == 0:
            return []

        results = self._collection.query(
            query_embeddings=[embedding],
            n_results=min(top_k, self._collection.count()),
        )
        ids = results.get("ids", [[]])[0]
        distances = results.get("distances", [[]])[0]
        candidates: list[tuple[str, float]] = []
        for thought_id, distance in zip(ids, distances, strict=False):
            similarity = 1.0 - float(distance)
            if similarity >= threshold:
                candidates.append((thought_id, similarity))
        return candidates

    def clear(self) -> None:
        assert self._client is not None
        try:
            self._client.delete_collection(COLLECTION_NAME)
        except Exception:
            pass
        self._collection = self._client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    async def upsert_async(self, thought_id: str, embedding: list[float], text: str) -> None:
        await asyncio.to_thread(self.upsert, thought_id, embedding, text)

    async def find_similar_async(
        self,
        embedding: list[float],
        threshold: float,
        top_k: int,
    ) -> list[tuple[str, float]]:
        return await asyncio.to_thread(self.find_similar, embedding, threshold, top_k)

    async def clear_async(self) -> None:
        await asyncio.to_thread(self.clear)
