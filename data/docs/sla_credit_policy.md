---
doc_id: policy-sla-2026
access_level: support_l1
category: legal_policy
---
# Kestrel Cloud SLA & Service Credit Policy

## Uptime Guarantees
- **Starter:** Best effort (No SLA credits).
- **Growth:** 99.5% monthly uptime.
- **Enterprise:** 99.95% monthly uptime.

## Credit Eligibility Rules
- **500 Internal Server Errors** caused by Kestrel Cloud count toward downtime.
  - Growth: 10% monthly credit if uptime drops below 99.5%.
  - Enterprise: 15% monthly credit if uptime drops below 99.95%; 25% if below 99.0%.
- **429 Rate Limit Errors** caused by a customer exceeding their own plan quota are **strictly excluded** from SLA credits. No refunds or credits are issued for customer-induced quota breaches.
