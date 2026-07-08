import asyncio

from sentence_transformers import SentenceTransformer

_model: SentenceTransformer | None = None


def load_model() -> None:
    global _model
    _model = SentenceTransformer("all-MiniLM-L6-v2")


def _encode(text: str) -> list[float]:
    if _model is None:
        raise RuntimeError("Embedding model not loaded")
    vector = _model.encode(text, normalize_embeddings=True)
    return vector.tolist()


async def embed(text: str) -> list[float]:
    return await asyncio.to_thread(_encode, text)
