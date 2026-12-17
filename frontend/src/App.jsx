import { useCallback, useEffect, useMemo, useState } from "react";
import { apiFetch } from "./api";

export default function App() {
  const [user, setUser] = useState(null);
  const [checkingAuth, setCheckingAuth] = useState(true);
  const [teams, setTeams] = useState([]);
  const [signals, setSignals] = useState([]);
  const [filters, setFilters] = useState({
    source: "",
    risk_level: "",
    team: "",
  });

  // Login form state
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [loginLoading, setLoginLoading] = useState(false);
  const [loginError, setLoginError] = useState("");

  // Dashboard state
  const [noteDrafts, setNoteDrafts] = useState({});
  const [expandedNotes, setExpandedNotes] = useState({});
  const [collecting, setCollecting] = useState(false);
  const [updatingSignalId, setUpdatingSignalId] = useState(null);
  const [statusMessage, setStatusMessage] = useState("");
  const [errorMessage, setErrorMessage] = useState("");

  const loadSignals = useCallback(async (activeFilters) => {
    const params = new URLSearchParams();
    if (activeFilters.source) params.set("source", activeFilters.source);
    if (activeFilters.risk_level) params.set("risk_level", activeFilters.risk_level);
    if (activeFilters.team) params.set("team", activeFilters.team);

    const query = params.toString() ? `?${params.toString()}` : "";
    const data = await apiFetch(`/api/signals/${query}`);
    setSignals(data);
  }, []);

  const loadSession = useCallback(async () => {
    setCheckingAuth(true);
    try {
      await apiFetch("/api/auth/csrf/");
      const [meData, teamsData] = await Promise.all([
        apiFetch("/api/me/"),
        apiFetch("/api/teams/"),
      ]);
      setUser(meData);
      setTeams(teamsData);
      await loadSignals(filters);
    } catch {
      setUser(null);
    } finally {
      setCheckingAuth(false);
    }
  }, [loadSignals]);

  useEffect(() => {
    loadSession();
  }, [loadSession]);

  useEffect(() => {
    if (!user) return;
    loadSignals(filters).catch((err) => setErrorMessage(err.message));
  }, [filters, user, loadSignals]);

  async function handleLogin(e) {
    e.preventDefault();
    setLoginLoading(true);
    setLoginError("");
    try {
      await apiFetch("/api/auth/csrf/");
      await apiFetch("/api/auth/login/", {
        method: "POST",
        body: JSON.stringify({ username, password }),
      });
      setUsername("");
      setPassword("");
      await loadSession();
    } catch (err) {
      setLoginError(err.message || "Unable to sign in.");
    } finally {
      setLoginLoading(false);
    }
  }

  async function handleLogout() {
    try {
      await apiFetch("/api/auth/logout/", { method: "POST" });
    } finally {
      setUser(null);
      setSignals([]);
      setTeams([]);
      setStatusMessage("");
      setErrorMessage("");
    }
  }

  async function handleCollect() {
    setCollecting(true);
    setErrorMessage("");
    setStatusMessage("");
    try {
      const res = await apiFetch("/api/signals/collect/", { method: "POST" });
      setStatusMessage(`Signals refreshed: ${JSON.stringify(res.collected)}`);
      await loadSignals(filters);
    } catch (err) {
      setErrorMessage(err.message);
    } finally {
      setCollecting(false);
    }
  }

  async function handleRiskChange(signalId, newRisk) {
    setUpdatingSignalId(signalId);
    setErrorMessage("");
    setStatusMessage("");
    try {
      await apiFetch(`/api/signals/${signalId}/`, {
        method: "PATCH",
        body: JSON.stringify({ risk_level: newRisk }),
      });
      setStatusMessage(`Updated signal #${signalId} risk level to ${newRisk}.`);
      await loadSignals(filters);
    } catch (err) {
      setErrorMessage(err.message);
    } finally {
      setUpdatingSignalId(null);
    }
  }

  async function handleAddNote(signalId, e) {
    e.preventDefault();
    const body = (noteDrafts[signalId] || "").trim();
    if (!body) return;
    setErrorMessage("");
    try {
      await apiFetch(`/api/signals/${signalId}/notes/`, {
        method: "POST",
        body: JSON.stringify({ body }),
      });
      setNoteDrafts((prev) => ({ ...prev, [signalId]: "" }));
      await loadSignals(filters);
    } catch (err) {
      setErrorMessage(err.message);
    }
  }

  function canEditSignal(sig) {
    if (!user) return false;
    if (user.role === "ADMIN") return true;
    if (user.role === "MANAGER") return sig.team === user.team?.id;
    return sig.assigned_to === user.id;
  }

  const stats = useMemo(() => {
    const high = signals.filter((s) => s.risk_level === "HIGH").length;
    const medium = signals.filter((s) => s.risk_level === "MEDIUM").length;
    const notesTotal = signals.reduce((acc, s) => acc + (s.notes?.length || 0), 0);
    return { total: signals.length, high, medium, notesTotal };
  }, [signals]);

  if (checkingAuth) {
    return (
      <main className="auth-page">
        <p style={{ color: "#64748b" }}>Loading Supply &amp; Market Tracker Hub...</p>
      </main>
    );
  }

  if (!user) {
    return (
      <main className="auth-page">
        <div className="auth-card">
          <div className="auth-brand">
            <div className="auth-logo">SM</div>
            <div>
              <h1>Supply &amp; Market Hub</h1>
              <p className="subtitle">Sign in to view your team signals</p>
            </div>
          </div>

          {loginError && <div className="alert alert-error">{loginError}</div>}

          <form onSubmit={handleLogin}>
            <div className="form-group">
              <label htmlFor="username">Username</label>
              <input
                id="username"
                className="input"
                type="text"
                autoComplete="username"
                placeholder="e.g. admin_ops"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                required
              />
            </div>

            <div className="form-group">
              <label htmlFor="password">Password</label>
              <input
                id="password"
                className="input"
                type="password"
                autoComplete="current-password"
                placeholder="Enter password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>

            <button
              type="submit"
              className="btn btn-primary btn-full"
              disabled={loginLoading}
            >
              {loginLoading ? "Signing in..." : "Sign in"}
            </button>
          </form>

          <div className="demo-hint">
            <strong>Seeded test accounts:</strong>
            <br />
            <code>admin_ops</code> · <code>manager_emea</code> · <code>member_emea</code>
          </div>
        </div>
      </main>
    );
  }

  return (
    <div>
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand-row">
            <div className="auth-logo" style={{ width: 34, height: 34, fontSize: "0.95rem" }}>
              SM
            </div>
            <div>
              <h1 className="brand-title">Supply &amp; Market Tracker Hub</h1>
              <p className="brand-meta">
                {user.organisation_name}
                {user.team?.name ? ` · ${user.team.name}` : ""}
              </p>
            </div>
          </div>

          <div className="topbar-actions">
            <span className="role-pill">{user.role}</span>
            <span style={{ fontSize: "0.85rem", fontWeight: 600 }}>{user.username}</span>
            {user.role === "ADMIN" && (
              <button
                className="btn btn-primary btn-sm"
                onClick={handleCollect}
                disabled={collecting}
              >
                {collecting ? "Collecting..." : "Collect Signals"}
              </button>
            )}
            <button className="btn btn-secondary btn-sm" onClick={handleLogout}>
              Sign out
            </button>
          </div>
        </div>
      </header>

      <main className="container">
        {statusMessage && <div className="alert alert-success">{statusMessage}</div>}
        {errorMessage && <div className="alert alert-error">{errorMessage}</div>}

        <section className="stats-grid">
          <div className="stat-card">
            <div className="stat-label">Visible Signals</div>
            <div className="stat-value">{stats.total}</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">High Risk</div>
            <div className="stat-value" style={{ color: "#dc2626" }}>
              {stats.high}
            </div>
          </div>
          <div className="stat-card">
            <div className="stat-label">Medium Risk</div>
            <div className="stat-value" style={{ color: "#ca8a04" }}>
              {stats.medium}
            </div>
          </div>
          <div className="stat-card">
            <div className="stat-label">Total Notes</div>
            <div className="stat-value">{stats.notesTotal}</div>
          </div>
        </section>

        <section className="filter-bar">
          <select
            className="select"
            value={filters.source}
            onChange={(e) => setFilters((f) => ({ ...f, source: e.target.value }))}
          >
            <option value="">All Sources</option>
            <option value="frankfurter">Frankfurter (FX)</option>
            <option value="open_meteo">Open-Meteo (Weather)</option>
            <option value="news">News</option>
          </select>

          <select
            className="select"
            value={filters.risk_level}
            onChange={(e) => setFilters((f) => ({ ...f, risk_level: e.target.value }))}
          >
            <option value="">All Risk Levels</option>
            <option value="LOW">Low</option>
            <option value="MEDIUM">Medium</option>
            <option value="HIGH">High</option>
          </select>

          <select
            className="select"
            value={filters.team}
            onChange={(e) => setFilters((f) => ({ ...f, team: e.target.value }))}
          >
            <option value="">All Teams</option>
            {teams.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </select>
        </section>

        <section className="signal-list">
          {signals.length === 0 ? (
            <div className="empty-state">No signals match the current filters.</div>
          ) : (
            signals.map((sig) => {
              const isOpen = !!expandedNotes[sig.id];
              const editable = canEditSignal(sig);

              return (
                <article key={sig.id} className="signal-card">
                  <div className="signal-header">
                    <div>
                      <h2 className="signal-title">{sig.title}</h2>
                      <div className="signal-meta">
                        <span className="badge badge-source">{sig.source_name}</span>
                        {sig.team_name && <span>{sig.team_name}</span>}
                        {sig.assigned_to_username && (
                          <span>· Assigned to {sig.assigned_to_username}</span>
                        )}
                      </div>
                    </div>
                    <span className={`badge badge-${sig.risk_level}`}>{sig.risk_level}</span>
                  </div>

                  <p className="signal-summary">{sig.summary}</p>

                  <div className="signal-footer">
                    <div>
                      {sig.metric_value !== null && sig.metric_value !== undefined && (
                        <span className="metric-chip">Metric: {sig.metric_value}</span>
                      )}
                    </div>

                    <div className="inline-controls">
                      {editable && (
                        <select
                          className="select"
                          style={{ width: "auto", padding: "0.35rem 0.6rem", fontSize: "0.8rem" }}
                          value={sig.risk_level}
                          disabled={updatingSignalId === sig.id}
                          onChange={(e) => handleRiskChange(sig.id, e.target.value)}
                          title="Update risk level"
                        >
                          <option value="LOW">LOW</option>
                          <option value="MEDIUM">MEDIUM</option>
                          <option value="HIGH">HIGH</option>
                        </select>
                      )}

                      <button
                        className="btn btn-secondary btn-sm"
                        onClick={() =>
                          setExpandedNotes((prev) => ({ ...prev, [sig.id]: !prev[sig.id] }))
                        }
                      >
                        Notes ({sig.notes?.length || 0}) {isOpen ? "▲" : "▼"}
                      </button>
                    </div>
                  </div>

                  {isOpen && (
                    <div className="notes-panel">
                      {(sig.notes || []).length > 0 ? (
                        <ul className="notes-list">
                          {sig.notes.map((n) => (
                            <li key={n.id} className="note-item">
                              <strong>{n.author_username}:</strong> {n.body}
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <p style={{ fontSize: "0.82rem", color: "#64748b", marginTop: 0 }}>
                          No notes yet.
                        </p>
                      )}

                      <form className="note-form" onSubmit={(e) => handleAddNote(sig.id, e)}>
                        <input
                          className="input"
                          type="text"
                          placeholder="Add a note..."
                          value={noteDrafts[sig.id] || ""}
                          onChange={(e) =>
                            setNoteDrafts((prev) => ({ ...prev, [sig.id]: e.target.value }))
                          }
                        />
                        <button type="submit" className="btn btn-primary btn-sm">
                          Post
                        </button>
                      </form>
                    </div>
                  )}
                </article>
              );
            })
          )}
        </section>
      </main>
    </div>
  );
}