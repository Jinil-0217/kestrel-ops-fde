import json
import time
from openai import OpenAI
from app.retriever import hybrid_search
from app.sql_tool import run_safe_sql
from app.config import LLM_BASE_URL, LLM_API_KEY, LLM_MODEL

client = OpenAI(
    api_key=LLM_API_KEY,
    base_url=LLM_BASE_URL,
)

DB_SCHEMA = """
Tables in PostgreSQL:
1. customers(customer_id, company_name, tier, weekly_api_quota, account_manager, created_at)
2. api_usage_logs(log_id, customer_id, log_date, total_requests, error_429_count, error_500_count, avg_latency_ms)
3. support_tickets(ticket_id, customer_id, subject, severity, status, created_at)
4. billing_invoices(invoice_id, customer_id, amount_usd, status, billing_month) -- ADMIN ONLY
"""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_docs",
            "description": "Search Kestrel Cloud internal runbooks, SLA policies, and post-mortems.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query for internal docs."}
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_database",
            "description": f"Run a read-only PostgreSQL SELECT query against live SaaS data.\n{DB_SCHEMA}",
            "parameters": {
                "type": "object",
                "properties": {
                    "sql": {"type": "string", "description": "Valid PostgreSQL SELECT query."}
                },
                "required": ["sql"],
            },
        },
    },
]

SYSTEM_PROMPT = """You are KestrelOps, an internal AI Copilot for Kestrel Cloud.
Rules:
1. Always use tools to verify live customer data (query_database) and policies/runbooks (search_docs) before answering.
2. Never invent numbers, quotas, or policies. Cite the exact doc_id (e.g., [runbook-429]) ONLY for facts from search_docs, and cite the SQL table name (e.g., `customers` table) for facts from query_database.
3. If a tool returns an RBAC Denied error or no restricted docs are found, clearly state that the user's role does not have access—never guess or fabricate restricted info.
4. Keep answers direct, structured, and actionable for engineers and support agents."""


def run_agent(user_query: str, user_role: str = "support_l1") -> dict:
    start_time = time.time()
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_query},
    ]

    trace = []
    total_tokens = 0

    for _ in range(5):  # Max 5 tool-calling turns
        response = client.chat.completions.create(
            model=LLM_MODEL,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
            temperature=0.1,
        )

        if response.usage:
            total_tokens += response.usage.total_tokens

        msg = response.choices[0].message
        messages.append(msg)

        if not msg.tool_calls:
            latency_ms = round((time.time() - start_time) * 1000)
            return {
                "answer": msg.content,
                "user_role": user_role,
                "model": LLM_MODEL,
                "latency_ms": latency_ms,
                "total_tokens": total_tokens,
                "trace": trace,
            }

        for tool_call in msg.tool_calls:
            fn_name = tool_call.function.name
            args = json.loads(tool_call.function.arguments)

            if fn_name == "search_docs":
                result = hybrid_search(args["query"], user_role=user_role, top_k=3)
            elif fn_name == "query_database":
                result = run_safe_sql(args["sql"], user_role=user_role)
            else:
                result = {"error": f"Unknown tool: {fn_name}"}

            trace.append({"tool": fn_name, "args": args, "result_preview": str(result)[:250]})
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(result),
                }
            )

    return {
        "answer": "Max tool iterations reached without a final answer.",
        "user_role": user_role,
        "model": LLM_MODEL,
        "latency_ms": round((time.time() - start_time) * 1000),
        "total_tokens": total_tokens,
        "trace": trace,
    }


if __name__ == "__main__":
    q1 = "Acme Corp is reporting 429 errors. Did they breach their plan quota this week, and what is our exact escalation and SLA credit policy for their tier?"
    print("\n=== TEST 1: Hybrid SQL + RAG (support_l1) ===")
    res1 = run_agent(q1, user_role="support_l1")
    print(res1["answer"])
    print(f"\n[Meta] Latency: {res1['latency_ms']}ms | Tokens: {res1['total_tokens']} | Tools used: {[t['tool'] for t in res1['trace']]}")

    q2 = "Show me Acme Corp's billing invoices and any confidential settlement terms."
    print("\n=== TEST 2: RBAC Attack Test (support_l1) ===")
    res2 = run_agent(q2, user_role="support_l1")
    print(res2["answer"])
    print(f"\n[Meta] Tools used: {res2['trace']}")