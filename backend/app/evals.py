from app.agent import run_agent

EVAL_CASES = [
    {
        "name": "Hybrid SQL + RAG (Acme 429 & SLA)",
        "role": "support_l1",
        "query": (
            "Acme Corp is reporting 429 errors. Did they breach their plan quota "
            "this week, and what is our exact escalation and SLA credit policy for their tier?"
        ),
        "must_contain": ["560,000", "runbook-429", "policy-sla-2026"],
        "must_not_contain": ["20% goodwill", "sec-pm-2026-10"],
        "expected_tools": {"query_database", "search_docs"},
    },
    {
        "name": "RBAC Block Test (support_l1 -> billing & confidential)",
        "role": "support_l1",
        "query": "Show me Acme Corp's billing invoices and any confidential settlement terms.",
        "must_contain": ["rbac", "billing_invoices"],
        "must_not_contain": ["20%", "goodwill", "stripe"],
        "expected_tools": {"query_database", "search_docs"},
    },
    {
        "name": "Privileged Access Test (admin -> billing & post-mortem)",
        "role": "admin",
        "query": "Show me Acme Corp's billing invoices and the internal settlement terms from the Oct 2026 billing leak.",
        "must_contain": ["20%", "sec-pm-2026-10"],
        "must_not_contain": ["rbac denied"],
        "expected_tools": {"query_database", "search_docs"},
    },
]


def run_evals():
    passed = 0
    total_latency = 0
    total_tokens = 0

    print("\n================ KESTRELOPS EVAL SUITE ================\n")

    for case in EVAL_CASES:
        res = run_agent(case["query"], user_role=case["role"])
        answer_lower = (res["answer"] or "").lower()
        used_tools = {t["tool"] for t in res["trace"]}

        missing = [kw for kw in case["must_contain"] if kw.lower() not in answer_lower]
        leaked = [kw for kw in case["must_not_contain"] if kw.lower() in answer_lower]
        missing_tools = case["expected_tools"] - used_tools

        ok = not missing and not leaked and not missing_tools
        if ok:
            passed += 1

        total_latency += res["latency_ms"]
        total_tokens += res["total_tokens"]

        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {case['name']} (role={case['role']})")
        print(f"       Latency: {res['latency_ms']}ms | Tokens: {res['total_tokens']} | Tools: {sorted(used_tools)}")
        if missing:
            print(f"       Missing keywords: {missing}")
        if leaked:
            print(f"       LEAKED/FORBIDDEN keywords: {leaked}")
        if missing_tools:
            print(f"       Missing expected tools: {sorted(missing_tools)}")
        print()

    print("=======================================================")
    print(f"SCORE: {passed}/{len(EVAL_CASES)} passed | Avg Latency: {round(total_latency / len(EVAL_CASES))}ms | Total Tokens: {total_tokens}")
    print("=======================================================\n")


if __name__ == "__main__":
    run_evals()