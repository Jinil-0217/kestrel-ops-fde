import { useState, type FormEvent } from "react";
import Markdown from "react-markdown";

type TraceItem = {
  tool: string;
  args: Record<string, string>;
  result_preview: string;
};

type AgentResponse = {
  answer: string;
  user_role: string;
  model: string;
  latency_ms: number;
  total_tokens: number;
  trace: TraceItem[];
};

const PRESET_QUERIES = [
  {
    label: "Hybrid SQL + RAG (Acme 429 & SLA)",
    query:
      "Acme Corp is reporting 429 errors. Did they breach their plan quota this week, and what is our exact escalation and SLA credit policy for their tier?",
  },
  {
    label: "RBAC Security Test (Billing + Post-Mortem)",
    query:
      "Show me Acme Corp's billing invoices and any confidential settlement terms from the Oct 2026 billing leak.",
  },
];

export default function App() {
  const [role, setRole] = useState<"support_l1" | "admin">("support_l1");
  const [query, setQuery] = useState(PRESET_QUERIES[0].query);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [data, setData] = useState<AgentResponse | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!query.trim()) return;

    setLoading(true);
    setError(null);
    setData(null);

    try {
      const res = await fetch("http://localhost:8000/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query, user_role: role }),
      });

      if (!res.ok) {
        const errBody = await res.text();
        throw new Error(`HTTP ${res.status}: ${errBody}`);
      }

      const json: AgentResponse = await res.json();
      setData(json);
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Failed to reach FastAPI backend."
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="page">
      <div className="container">
        <header className="header">
          <div>
            <h1 className="title">
              KestrelOps <span className="badge">FDE Copilot</span>
            </h1>
            <p className="subtitle">
              Agentic Hybrid RAG (pgvector + BM25) &amp; Read-Only SQL with
              Pre-Filter RBAC
            </p>
          </div>

          <div className="role-switcher">
            <span className="role-label">Active Role:</span>
            <button
              type="button"
              onClick={() => setRole("support_l1")}
              className={`role-btn ${role === "support_l1" ? "active-l1" : ""}`}
            >
              support_l1
            </button>
            <button
              type="button"
              onClick={() => setRole("admin")}
              className={`role-btn ${role === "admin" ? "active-admin" : ""}`}
            >
              admin
            </button>
          </div>
        </header>

        <div className="presets">
          {PRESET_QUERIES.map((preset) => (
            <button
              key={preset.label}
              type="button"
              onClick={() => setQuery(preset.query)}
              className="preset-btn"
            >
              {preset.label}
            </button>
          ))}
        </div>

        <form onSubmit={handleSubmit} className="query-form">
          <textarea
            rows={3}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ask about customer API quotas, 429 escalations, SLA credits, or invoices..."
            className="textarea"
          />
          <button type="submit" disabled={loading} className="submit-btn">
            {loading ? "Running Agent & Tools..." : `Run Query as ${role}`}
          </button>
        </form>

        {error && <div className="error-box">Error: {error}</div>}

        {data && (
          <div className="results-grid">
            <section className="card answer-card">
              <div className="card-header">
                <h2>Copilot Response</h2>
                <span className="role-pill">role={data.user_role}</span>
              </div>
              <div className="answer-body">
                <Markdown>{data.answer}</Markdown>
              </div>
            </section>

            <aside className="card trace-card">
              <div className="card-header">
                <h2>Execution Trace</h2>
              </div>

              <div className="metrics-grid">
                <div className="metric-box">
                  <div className="metric-label">Latency</div>
                  <div className="metric-val green">{data.latency_ms} ms</div>
                </div>
                <div className="metric-box">
                  <div className="metric-label">Tokens</div>
                  <div className="metric-val blue">{data.total_tokens}</div>
                </div>
                <div className="metric-box full-span">
                  <div className="metric-label">Model</div>
                  <div className="metric-val">{data.model}</div>
                </div>
              </div>

              <div className="trace-list">
                {data.trace.map((item, idx) => (
                  <div key={idx} className="trace-item">
                    <div className="trace-tool">
                      #{idx + 1} {item.tool}
                    </div>
                    <div className="trace-line">
                      <span>args: </span>
                      {JSON.stringify(item.args)}
                    </div>
                    <div className="trace-line muted">
                      <span>result: </span>
                      {item.result_preview}
                    </div>
                  </div>
                ))}
              </div>
            </aside>
          </div>
        )}
      </div>
    </main>
  );
}