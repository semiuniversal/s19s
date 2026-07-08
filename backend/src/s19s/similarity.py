import numpy as np

from s19s.models import Thought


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
        score = float(np.dot(new_vec, node_vec))
        if score >= threshold:
            candidates.append((node.id, score))

    candidates.sort(key=lambda item: item[1], reverse=True)
    return candidates[:top_k]
