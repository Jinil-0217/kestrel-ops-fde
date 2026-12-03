---
doc_id: runbook-429
access_level: support_l1
category: engineering_runbook
---
# API Rate Limits & 429 Escalation Runbook

## Tier Quotas (Weekly)
- **Starter:** 20,000 requests/week. Hard cap; returns 429 Too Many Requests immediately.
- **Growth:** 100,000 requests/week. Soft burst up to 110,000 before 429 kicks in.
- **Enterprise:** 500,000 requests/week. Soft burst up to 550,000.

## Escalation Procedure for 429 Errors
1. Check api_usage_logs to confirm if the customer actually breached their weekly quota.
2. If they breached the quota:
   - **Starter/Growth:** Send self-serve upgrade link. Do not override limits.
   - **Enterprise:** Page the Account Manager immediately and grant a temporary 48-hour +25% burst override via the Internal Admin Console.
3. If they did NOT breach the quota and are still getting 429s, escalate as a **P1 Incident** to the API Gateway team (#oncall-gateway).
