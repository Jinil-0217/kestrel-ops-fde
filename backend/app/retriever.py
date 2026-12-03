from fastembed import TextEmbedding
from rank_bm25 import BM25Okapi
from app.db import get_connection

# Load embedding model once at module level
_embed_model = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")

ROLE_PERMISSIONS = {
    "support_l1": ["support_l1"],
    "admin": ["support_l1", "admin_only"],
}


def get_allowed_levels(user_role: str) -> list[str]:
    if user_role not in ROLE_PERMISSIONS:
        raise ValueError(f"Unknown role: {user_role}")
    return ROLE_PERMISSIONS[user_role]


def hybrid_search(query: str, user_role: str = "support_l1", top_k: int = 3) -> list[dict]:
    allowed_levels = get_allowed_levels(user_role)
    query_vector = list(_embed_model.embed([query]))[0].tolist()

    conn = get_connection()
    with conn.cursor() as cur:
        # 1. Vector Search (pgvector cosine distance <=>) with RBAC pre-filter
        cur.execute(
            """
            SELECT chunk_id, doc_id, source_file, access_level, content
            FROM doc_chunks
            WHERE access_level = ANY(%s)
            ORDER BY embedding <=> %s::vector
            LIMIT %s
            """,
            (allowed_levels, query_vector, top_k * 2),
        )
        vector_rows = cur.fetchall()

        # 2. Fetch allowed corpus for BM25 keyword search (RBAC pre-filtered)
        cur.execute(
            """
            SELECT chunk_id, doc_id, source_file, access_level, content
            FROM doc_chunks
            WHERE access_level = ANY(%s)
            """,
            (allowed_levels,),
        )
        corpus_rows = cur.fetchall()
    conn.close()

    if not corpus_rows:
        return []

    # Build lookup map by chunk_id
    chunk_map = {
        row[0]: {
            "chunk_id": row[0],
            "doc_id": row[1],
            "source_file": row[2],
            "access_level": row[3],
            "content": row[4],
        }
        for row in corpus_rows
    }

    # BM25 ranking
    tokenized_corpus = [row[4].lower().split() for row in corpus_rows]
    bm25 = BM25Okapi(tokenized_corpus)
    bm25_scores = bm25.get_scores(query.lower().split())

    bm25_ranked = sorted(
        zip([row[0] for row in corpus_rows], bm25_scores),
        key=lambda x: x[1],
        reverse=True,
    )

    # 3. Reciprocal Rank Fusion (RRF)
    rrf_k = 60
    rrf_scores: dict[int, float] = {}

    for rank, row in enumerate(vector_rows, start=1):
        cid = row[0]
        rrf_scores[cid] = rrf_scores.get(cid, 0.0) + 1.0 / (rrf_k + rank)

    for rank, (cid, score) in enumerate(bm25_ranked[: top_k * 2], start=1):
        if score > 0:
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + 1.0 / (rrf_k + rank)

    # Sort final results by RRF score
    final_ids = sorted(rrf_scores.keys(), key=lambda cid: rrf_scores[cid], reverse=True)[:top_k]

    results = []
    for cid in final_ids:
        item = chunk_map[cid].copy()
        item["rrf_score"] = round(rrf_scores[cid], 4)
        results.append(item)

    return results


if __name__ == "__main__":
    print("--- TEST 1: support_l1 asking about 429 & SLA ---")
    for r in hybrid_search("Acme Corp 429 rate limit escalation and SLA credit", user_role="support_l1"):
        print(f"[{r['doc_id']} | {r['access_level']} | score={r['rrf_score']}] {r['content'][:70]}...")

    print("\n--- TEST 2: support_l1 asking about CONFIDENTIAL billing leak (RBAC block test) ---")
    for r in hybrid_search("Oct 2026 billing webhook leak settlement", user_role="support_l1"):
        print(f"[{r['doc_id']} | {r['access_level']} | score={r['rrf_score']}] {r['content'][:70]}...")

    print("\n--- TEST 3: admin asking about CONFIDENTIAL billing leak ---")
    for r in hybrid_search("Oct 2026 billing webhook leak settlement", user_role="admin"):
        print(f"[{r['doc_id']} | {r['access_level']} | score={r['rrf_score']}] {r['content'][:70]}...")