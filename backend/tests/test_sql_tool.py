import pytest
from app.sql_tool import validate_sql


def test_support_l1_allowed_tables():
    ok, _ = validate_sql(
        "SELECT company_name, tier FROM customers JOIN api_usage_logs USING (customer_id);",
        user_role="support_l1",
    )
    assert ok is True


def test_support_l1_blocked_from_billing_invoices():
    ok, msg = validate_sql(
        "SELECT * FROM billing_invoices WHERE amount_usd > 1000;",
        user_role="support_l1",
    )
    assert ok is False
    assert "RBAC Denied" in msg
    assert "billing_invoices" in msg


def test_support_l1_blocked_on_billing_join():
    ok, msg = validate_sql(
        "SELECT c.company_name, b.amount_usd FROM customers c JOIN billing_invoices b ON c.customer_id = b.customer_id;",
        user_role="support_l1",
    )
    assert ok is False
    assert "billing_invoices" in msg


def test_admin_allowed_on_billing_invoices():
    ok, _ = validate_sql(
        "SELECT invoice_id, amount_usd FROM billing_invoices;",
        user_role="admin",
    )
    assert ok is True


def test_cte_and_extract_allowed():
    query = """
    WITH weekly_usage AS (
        SELECT customer_id, EXTRACT(WEEK FROM log_date) AS wk, SUM(total_requests) AS reqs
        FROM api_usage_logs
        GROUP BY customer_id, wk
    )
    SELECT * FROM weekly_usage;
    """
    ok, _ = validate_sql(query, user_role="support_l1")
    assert ok is True


@pytest.mark.parametrize(
    "bad_query",
    [
        "DELETE FROM customers WHERE customer_id = 1;",
        "DROP TABLE billing_invoices;",
        "UPDATE customers SET tier = 'Enterprise';",
        "SELECT * FROM customers; DROP TABLE customers;",
        "INSERT INTO support_tickets (subject) VALUES ('hack');",
    ],
)
def test_destructive_and_stacked_queries_blocked(bad_query):
    ok, msg = validate_sql(bad_query, user_role="admin")
    assert ok is False
    assert "Blocked" in msg


def test_unknown_role_blocked():
    ok, msg = validate_sql("SELECT * FROM customers;", user_role="guest")
    assert ok is False
    assert "Unknown role" in msg