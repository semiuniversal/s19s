import numpy as np

from s19s.models import Thought


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b:
        return -1.0
    a_vec = np.array(a, dtype=np.float32)
    b_vec = np.array(b, dtype=np.float32)
    return float(np.dot(a_vec, b_vec))


def find_candidates(
    new_embedding: list[float],
    existing_nodes: list[Thought],
    threshold: float,
    top_k: int,
) -> list[tuple[str, float]]:
    if not existing_nodes or not new_embedding:
        return []

    new_vec = np.array(new_embedding, dtype=np.float32)
    candidates: list[tuple[str, float]] = []

    for node in existing_nodes:
        if not node.embedding:
            continue
        node_vec = np.array(node.embedding, dtype=np.float32)
        score = float(np.dot(new_vec, node_vec))  # normalized vectors → cosine similarity
        if score >= threshold:
            candidates.append((node.id, score))

    candidates.sort(key=lambda item: item[1], reverse=True)
    return candidates[:top_k]
