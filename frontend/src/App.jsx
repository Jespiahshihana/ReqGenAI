import { useState } from "react";
import { PieChart, Pie, Cell, Tooltip, Legend } from "recharts";
import "./App.css";

const API = "http://127.0.0.1:8000";

async function post(url, options) {
  const res = await fetch(`${API}${url}`, { method: "POST", ...options });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Request failed (${res.status})`);
  }
  return res.json();
}

export default function App() {
  const [file, setFile] = useState(null);
  const [status, setStatus] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [docId, setDocId] = useState(null);
  const [results, setResults] = useState(null);
  async function runAnalysis() {
    if (!file) return;
    setError("");
    setLoading(true);
    try {
      setStatus("Uploading document...");
      const form = new FormData();
      form.append("file", file);
      const doc = await post("/documents/upload", { body: form });

      setStatus("Extracting requirements...");
      await post(`/documents/${doc.id}/extract`);

      setStatus("Running rule-based checks...");
      await post(`/documents/${doc.id}/check`);

      setStatus("Analyzing with AI (this may take a few seconds)...");
      await post(`/documents/${doc.id}/analyze`);

      setStatus("Calculating scores...");
      await post(`/documents/${doc.id}/score`);

      const res = await fetch(`${API}/documents/${doc.id}/results`);
      setResults(await res.json());
      setDocId(doc.id);
      setStatus("Analysis complete.");
    } catch (e) {
      setError(e.message);
      setStatus("");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="page">
      <h1>ReqGenAI</h1>
      <p className="intro">
        ReqGenAI is an AI-powered software requirement analyzer that helps
        developers and requirement engineers evaluate the quality of Software
        Requirements Specification (SRS) documents. Upload a PDF, DOCX or TXT
        file.
      </p>

      <div className="card">
        <input
          type="file"
          accept=".pdf,.docx,.txt"
          onChange={(e) => setFile(e.target.files[0])}
        />
        <button onClick={runAnalysis} disabled={!file || loading}>
          {loading ? "Analyzing..." : "Analyze SRS"}
        </button>
        {status && <p className="status">{status}</p>}
        {error && <p className="error">{error}</p>}
      </div>

        {results && <Results data={results} />}
    </div>
  );
}
const COLORS = { Good: "#16a34a", Moderate: "#f59e0b", Poor: "#dc2626" };

function Results({ data }) {
  const chartData = Object.entries(data.distribution)
    .map(([name, value]) => ({ name, value }))
    .filter((d) => d.value > 0);

  return (
    <div>
      <h2>Results for {data.document.filename}</h2>
      <a href={`${API}/documents/${data.document.id}/report.pdf`}>
        <button>Download PDF report</button>
      </a>

      <div className="summary">
        <div className="box">
          <div className="big">{data.document.overall_score ?? "-"}</div>
          <div>Overall score (out of 100)</div>
        </div>
        <div className="box">
          <div className="big">{data.requirements.length}</div>
          <div>Requirements analyzed</div>
        </div>
        <div className="box">
          <div className="big">{data.type_counts.functional} / {data.type_counts["non-functional"]}</div>
          <div>Functional / Non-functional</div>
        </div>
      </div>

      <h3>Quality distribution</h3>
      <PieChart width={360} height={260}>
        <Pie data={chartData} dataKey="value" nameKey="name" outerRadius={90} label>
          {chartData.map((d) => (
            <Cell key={d.name} fill={COLORS[d.name]} />
          ))}
        </Pie>
        <Tooltip />
        <Legend />
      </PieChart>

      <h3>Requirements</h3>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>ID</th><th>Original</th><th>Improved (AI)</th>
              <th>Type</th><th>Score</th><th>Level</th><th>Issues</th>
            </tr>
          </thead>
          <tbody>
            {data.requirements.map((r) => (
              <tr key={r.req_id}>
                <td>{r.req_id}</td>
                <td>{r.text}</td>
                <td>{r.improved}</td>
                <td>{r.type}</td>
                <td>{r.score}</td>
                <td><span className="badge" style={{ background: COLORS[r.level] }}>{r.level}</span></td>
                <td>
                  {r.issues.length === 0 ? "None" : (
                    <ul className="issues">
                      {r.issues.map((i, idx) => (
                        <li key={idx} title={i.explanation}>
                          {i.kind.replace("_", " ")}{i.span ? `: ${i.span}` : ""}
                        </li>
                      ))}
                    </ul>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="hint">Hover over an issue to see why it was flagged.</p>
    </div>
  );
}