import psycopg2
from pgvector.psycopg2 import register_vector
from app.config import DATABASE_URL


def get_connection():
    conn = psycopg2.connect(DATABASE_URL)
    register_vector(conn)
    return conn


def init_vector_table():
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS doc_chunks (
                chunk_id SERIAL PRIMARY KEY,
                doc_id VARCHAR(100) NOT NULL,
                source_file VARCHAR(255) NOT NULL,
                access_level VARCHAR(50) NOT NULL,
                category VARCHAR(100) NOT NULL,
                content TEXT NOT NULL,
                embedding vector(384) NOT NULL
            );
        """)
    conn.commit()
    conn.close()