import re
from app.db import get_connection

ALLOWED_TABLES = {
    "support_l1": {"customers", "api_usage_logs", "support_tickets"},
    "admin": {"customers", "api_usage_logs", "support_tickets", "billing_invoices"},
}

FORBIDDEN_KEYWORDS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|GRANT|REVOKE|COPY|EXECUTE)\b",
    re.IGNORECASE,
)


def validate_sql(query: str, user_role: str) -> tuple[bool, str]:
    cleaned = query.strip().rstrip(";")

    # 1. Block multiple statements
    if ";" in cleaned:
        return False, "Blocked: Multiple SQL statements are not allowed."

    # 2. Must start with SELECT or WITH
    if not re.match(r"^(SELECT|WITH)\b", cleaned, re.IGNORECASE):
        return False, "Blocked: Only read-only SELECT queries are allowed."

    # 3. Block mutating/DDL keywords
    if FORBIDDEN_KEYWORDS.search(cleaned):
        return False, "Blocked: Destructive or write SQL keywords are forbidden."

    # 4. Enforce table-level RBAC
    allowed = ALLOWED_TABLES.get(user_role)
    if not allowed:
        return False, f"Blocked: Unknown role '{user_role}'."

    # Ignore EXTRACT(... FROM ...) so column names aren't mistaken for tables
    sql_for_table_check = re.sub(
        r"\bEXTRACT\s*\([^)]*\)", "", cleaned, flags=re.IGNORECASE
    )

    # Allow CTE aliases defined in WITH clauses
    cte_names = {
        c.lower()
        for c in re.findall(
            r"\b(?:WITH|,)\s*([a-zA-Z_][a-zA-Z0-9_]*)\s+AS\s*\(",
            sql_for_table_check,
            re.IGNORECASE,
        )
    }

    # Extract table names after FROM or JOIN, excluding CTE aliases
    referenced_tables = {
        t.lower()
        for t in re.findall(
            r"\b(?:FROM|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_]*)",
            sql_for_table_check,
            re.IGNORECASE,
        )
    } - cte_names

    unauthorized = referenced_tables - allowed
    if unauthorized:
        return (
            False,
            f"RBAC Denied: Role '{user_role}' cannot query restricted table(s): {', '.join(sorted(unauthorized))}.",
        )

    return True, cleaned


def run_safe_sql(query: str, user_role: str = "support_l1") -> dict:
    is_valid, result_or_error = validate_sql(query, user_role)
    if not is_valid:
        return {"ok": False, "error": result_or_error, "rows": []}

    conn = get_connection()
    try:
        conn.rollback()  # Close the implicit transaction started by register_vector()
        conn.set_session(readonly=True)
        with conn.cursor() as cur:
            cur.execute(result_or_error)
            columns = [desc[0] for desc in cur.description]
            rows = cur.fetchmany(50)  # Hard cap at 50 rows
            formatted = [dict(zip(columns, [str(v) for v in row])) for row in rows]
            return {"ok": True, "sql": result_or_error, "row_count": len(formatted), "rows": formatted}
    except Exception as e:
        return {"ok": False, "error": f"SQL Execution Error: {str(e)}", "rows": []}
    finally:
        conn.close()