from __future__ import annotations

import math
import re
from collections import Counter

from app.knowledge.store import KnowledgeBaseStore
from app.schemas import KnowledgeChunk

_TOKEN_RE = re.compile(r"[a-z0-9_]+")


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


async def retrieve_chunks(
    query: str,
    kb_ids: list[str],
    store: KnowledgeBaseStore,
    top_k: int = 5,
    query_embedding: list[float] | None = None,
) -> list[KnowledgeChunk]:
    """Retrieve top-k chunks across the specified knowledge bases using offline-safe
    BM25/TF-IDF keyword scoring (plus optional cosine similarity when embeddings exist).
    Returns [] cleanly if kb_ids is empty.
    """
    if not kb_ids or not query.strip():
        return []

    all_chunks: list[KnowledgeChunk] = []
    for kb_id in kb_ids:
        kb = await store.get_kb(kb_id)
        if kb and kb.chunks:
            all_chunks.extend(kb.chunks)

    if not all_chunks:
        return []

    q_tokens = _tokenize(query)
    if not q_tokens:
        return all_chunks[:top_k]

    doc_tokens = [_tokenize(c.content) for c in all_chunks]
    num_docs = len(doc_tokens)
    avg_dl = sum(len(dt) for dt in doc_tokens) / max(1, num_docs)

    df: Counter[str] = Counter()
    for dt in doc_tokens:
        for term in set(dt):
            df[term] += 1

    k1 = 1.5
    b = 0.75
    scored: list[tuple[float, KnowledgeChunk]] = []

    for chunk, dt in zip(all_chunks, doc_tokens):
        tf = Counter(dt)
        dl = len(dt)
        bm25 = 0.0
        for term in q_tokens:
            if term not in tf:
                continue
            idf = math.log((num_docs - df[term] + 0.5) / (df[term] + 0.5) + 1.0)
            freq = tf[term]
            denom = freq + k1 * (1.0 - b + b * (dl / max(1.0, avg_dl)))
            bm25 += idf * (freq * (k1 + 1.0)) / max(1e-9, denom)

        score = bm25
        if query_embedding and chunk.embedding:
            score += 2.0 * max(0.0, _cosine_similarity(query_embedding, chunk.embedding))

        if score > 0.0:
            scored.append((score, chunk))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [chunk for _, chunk in scored[:top_k]]
