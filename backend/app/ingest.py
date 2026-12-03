import glob
import os
import yaml
from fastembed import TextEmbedding
from app.db import get_connection, init_vector_table


def parse_markdown_with_frontmatter(filepath: str):
    with open(filepath, "r", encoding="utf-8") as f:
        raw = f.read()

    parts = raw.split("---", 2)
    if len(parts) < 3:
        raise ValueError(f"Missing YAML frontmatter in {filepath}")

    metadata = yaml.safe_load(parts[1])
    body = parts[2].strip()
    return metadata, body


def chunk_by_section(text: str) -> list[str]:
    """Splits markdown by '##' headings so each chunk stays semantically intact."""
    sections = text.split("\n## ")
    chunks = []
    for i, sec in enumerate(sections):
        sec = sec.strip()
        if not sec:
            continue
        if i > 0:
            sec = "## " + sec
        chunks.append(sec)
    return chunks


def run_ingestion(docs_dir: str = "data/docs"):
    init_vector_table()
    model = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")

    conn = get_connection()
    with conn.cursor() as cur:
        # Clear old chunks so re-running ingestion is idempotent (no duplicates)
        cur.execute("TRUNCATE TABLE doc_chunks RESTART IDENTITY;")

        files = glob.glob(os.path.join(docs_dir, "*.md"))
        if not files:
            print(f"No .md files found in {docs_dir}")
            return

        total_chunks = 0
        for filepath in files:
            meta, body = parse_markdown_with_frontmatter(filepath)
            chunks = chunk_by_section(body)
            embeddings = list(model.embed(chunks))

            for chunk_text, emb in zip(chunks, embeddings):
                cur.execute(
                    """
                    INSERT INTO doc_chunks (doc_id, source_file, access_level, category, content, embedding)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (
                        meta["doc_id"],
                        os.path.basename(filepath),
                        meta["access_level"],
                        meta["category"],
                        chunk_text,
                        emb.tolist(),
                    ),
                )
                total_chunks += 1

    conn.commit()
    conn.close()
    print(f"Ingestion complete: {total_chunks} chunks stored in doc_chunks.")


if __name__ == "__main__":
    run_ingestion()