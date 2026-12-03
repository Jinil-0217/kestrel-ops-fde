-- Enable pgvector extension for hybrid RAG
CREATE EXTENSION IF NOT EXISTS vector;

-- 1. Customers table
CREATE TABLE customers (
    customer_id SERIAL PRIMARY KEY,
    company_name VARCHAR(100) NOT NULL,
    tier VARCHAR(20) NOT NULL CHECK (tier IN ('Starter', 'Growth', 'Enterprise')),
    weekly_api_quota INT NOT NULL,
    account_manager VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. API Usage Logs (daily aggregated metrics)
CREATE TABLE api_usage_logs (
    log_id SERIAL PRIMARY KEY,
    customer_id INT REFERENCES customers(customer_id),
    log_date DATE NOT NULL,
    total_requests INT NOT NULL,
    error_429_count INT DEFAULT 0,
    error_500_count INT DEFAULT 0,
    avg_latency_ms INT NOT NULL
);

-- 3. Support Tickets
CREATE TABLE support_tickets (
    ticket_id SERIAL PRIMARY KEY,
    customer_id INT REFERENCES customers(customer_id),
    subject VARCHAR(200) NOT NULL,
    severity VARCHAR(10) CHECK (severity IN ('P1', 'P2', 'P3')),
    status VARCHAR(20) CHECK (status IN ('Open', 'Escalated', 'Resolved')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 4. Restricted Table: Billing & Invoices (Admin-only for RBAC testing)
CREATE TABLE billing_invoices (
    invoice_id SERIAL PRIMARY KEY,
    customer_id INT REFERENCES customers(customer_id),
    amount_usd NUMERIC(10, 2) NOT NULL,
    status VARCHAR(20) CHECK (status IN ('Paid', 'Overdue', 'Credit_Issued')),
    billing_month VARCHAR(20) NOT NULL
);

-- Seed Customers
INSERT INTO customers (company_name, tier, weekly_api_quota, account_manager) VALUES
('Acme Corp', 'Enterprise', 500000, 'Priya Sharma'),
('FinPulse Ltd', 'Growth', 100000, 'Rohan Mehta'),
('ByteCraft', 'Starter', 20000, 'Ananya Iyer');

-- Seed API Usage (Acme Corp breached quota + getting 429s; FinPulse has 500 errors)
INSERT INTO api_usage_logs (customer_id, log_date, total_requests, error_429_count, error_500_count, avg_latency_ms) VALUES
(1, CURRENT_DATE - INTERVAL '2 days', 210000, 0, 2, 145),
(1, CURRENT_DATE - INTERVAL '1 day', 240000, 120, 1, 160),
(1, CURRENT_DATE, 110000, 845, 0, 180),
(2, CURRENT_DATE - INTERVAL '1 day', 45000, 0, 312, 890),
(3, CURRENT_DATE, 5000, 0, 0, 120);

-- Seed Support Tickets
INSERT INTO support_tickets (customer_id, subject, severity, status) VALUES
(1, 'Hitting 429 Too Many Requests on /v2/ingest endpoint', 'P1', 'Escalated'),
(2, 'Spike in 500 Internal Server Errors during batch sync', 'P2', 'Open');

-- Seed Billing (Restricted)
INSERT INTO billing_invoices (customer_id, amount_usd, status, billing_month) VALUES
(1, 12500.00, 'Paid', '2026-11'),
(2, 2400.00, 'Overdue', '2026-11'),
(3, 299.00, 'Paid', '2026-11');