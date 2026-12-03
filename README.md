# KestrelOps — Enterprise Agentic RAG & SQL Copilot

KestrelOps is an internal B2B SaaS operations copilot built for Support and Engineering teams. It combines **Hybrid RAG (`pgvector` + BM25 + RRF)** over internal runbooks with a **guarded, read-only Text-to-SQL engine** over live PostgreSQL operational tables, enforced by **pre-filter Role-Based Access Control (RBAC)**.

## Architecture

```mermaid
flowchart LR
    UI[React + TypeScript Console<br/>Nginx] -->|POST /chat + user_role| API[FastAPI Backend]
    API --> Agent[Tool-Calling Agent<br/>Gemini / Ollama OpenAI-Compatible]
    Agent -->|search_docs| RAG[Hybrid Retriever<br/>pgvector + BM25 + RRF]
    Agent -->|query_database| SQL[Safe Read-Only SQL Tool<br/>Regex + Table RBAC + RO Session]
    RAG -->|WHERE access_level = ANY| DB[(PostgreSQL + pgvector)]
    SQL -->|SELECT only| DB
```

## Live Demo & RBAC Enforcement

### `support_l1` Role (Blocked from Restricted Billing & Post-Mortem)
![support_l1 RBAC enforcement](docs/rbac-blocked-support-l1.png)

### `admin` Role (Authorized Access to Billing & Confidential Settlement)
![admin privileged access](docs/rbac-allowed-admin.png)

## Key Engineering Features
- **Pre-Filter RBAC (Zero Leakage):** Document access (`support_l1` vs `admin_only`) is filtered in the SQL `WHERE` clause *before* vector/BM25 retrieval. Table-level RBAC blocks `support_l1` from querying `billing_invoices`.
- **Hybrid Search with RRF:** Combines `BAAI/bge-small-en-v1.5` (`fastembed`) cosine similarity in `pgvector` with `BM25Okapi` exact keyword matching using Reciprocal Rank Fusion (`k=60`) so exact error codes (`429`, `sec-pm-2026-10`) rank accurately alongside semantic queries.
- **Guarded Read-Only SQL Tool:** Rejects non-`SELECT` queries, stacked statements, and DDL/DML keywords; parses CTE aliases cleanly; executes inside a PostgreSQL `readonly=True` session with a 50-row cap.
- **Execution Trace & Telemetry:** Every response returns latency (`ms`), token usage, exact SQL queries generated, and retrieved document previews.
- **Automated Evals & CI/CD:** Deterministic eval suite (`backend/app/evals.py`) scoring **3/3** on grounding and zero-leakage RBAC checks, paired with `pytest` SQL/RBAC unit tests (**11/11 passing**) and a GitHub Actions CI pipeline verifying backend tests, frontend TypeScript builds, and Docker image builds.

## Tech Stack
- **Backend:** Python 3.13, FastAPI, Uvicorn, OpenAI SDK (Gemini / Ollama compatible)
- **Database & Retrieval:** PostgreSQL 16, `pgvector`, `fastembed`, `rank-bm25`, `psycopg2`
- **Frontend:** React, TypeScript, Vite, `react-markdown`, Nginx
- **DevOps & Testing:** Docker, Docker Compose, GitHub Actions, `pytest`

## Quickstart (Full-Stack Docker)

### 1. Configure Environment
Create a `.env` file in the project root:
```env
POSTGRES_USER=kestrel_admin
POSTGRES_PASSWORD=kestrel_dev_pass
POSTGRES_DB=kestrel_ops
LLM_BASE_URL=[https://generativelanguage.googleapis.com/v1beta/openai/](https://generativelanguage.googleapis.com/v1beta/openai/)
LLM_API_KEY=your_api_key_here
LLM_MODEL=gemini-3.5-flash-lite
```

### 2. Start the Entire Stack
```bash
docker compose up --build
```
This builds and starts **PostgreSQL (`pgvector`)**, **FastAPI (`http://localhost:8000`)**, and the **React console (`http://localhost:5173`)**.

Open `http://localhost:5173` and toggle between `support_l1` and `admin` in the top-right switcher to test live RBAC enforcement.

---

## Local Ingestion, Evals & Unit Tests

If you need to re-ingest the markdown runbooks or run the automated evals and unit tests locally:

```bash
python -m venv venv
# Activate venv, then:
pip install -r requirements.txt

# Ingest runbooks into pgvector
PYTHONPATH=backend python -m app.ingest

# Run live LLM grounding & RBAC evals (3/3)
PYTHONPATH=backend python -m app.evals

# Run deterministic SQL/RBAC guardrail unit tests (11/11)
PYTHONPATH=backend pytest backend/tests -v
```