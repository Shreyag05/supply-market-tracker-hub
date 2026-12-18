import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { apiFetch } from "./api";

const URL_REGEX = /(https?:\/\/[^\s]+)/g;
const GOOGLE_SCRIPT_ID = "google-identity-services";

let gsiScriptPromise = null;
let initializedGsiClientId = null;
let activeGsiCredentialHandler = null;

function getCookie(name) {
  const match = document.cookie.match(new RegExp(`(^| )${name}=([^;]+)`));
  return match ? decodeURIComponent(match[2]) : "";
}

function loadGsiScript() {
  if (window.google?.accounts?.id) {
    return Promise.resolve(window.google.accounts.id);
  }
  if (gsiScriptPromise) return gsiScriptPromise;

  gsiScriptPromise = new Promise((resolve, reject) => {
    const existing = document.getElementById(GOOGLE_SCRIPT_ID);
    if (existing) {
      if (window.google?.accounts?.id) {
        resolve(window.google.accounts.id);
        return;
      }
      existing.addEventListener(
        "load",
        () => resolve(window.google?.accounts?.id),
        { once: true }
      );
      existing.addEventListener(
        "error",
        () => reject(new Error("Failed to load Google Sign-In.")),
        { once: true }
      );
      return;
    }

    const script = document.createElement("script");
    script.id = GOOGLE_SCRIPT_ID;
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.defer = true;
    script.onload = () => resolve(window.google?.accounts?.id);
    script.onerror = () => reject(new Error("Failed to load Google Sign-In."));
    document.head.appendChild(script);
  });

  return gsiScriptPromise;
}

function GoogleSignInButton({ onSuccess, onError }) {
  const buttonRef = useRef(null);
  const clientId = import.meta.env.VITE_GOOGLE_CLIENT_ID;
  const callbacksRef = useRef({ onSuccess, onError });
  callbacksRef.current = { onSuccess, onError };

  useEffect(() => {
    if (!clientId || !buttonRef.current) return;
    let cancelled = false;

    activeGsiCredentialHandler = async (response) => {
      if (cancelled) return;
      if (!response?.credential) {
        callbacksRef.current.onError?.("Google did not return a credential token.");
        return;
      }

      try {
        await apiFetch("/api/auth/csrf/");
        const csrfToken = getCookie("csrftoken");
        await apiFetch("/api/auth/google/", {
          method: "POST",
          headers: {
            ...(csrfToken ? { "X-CSRFToken": csrfToken } : {}),
          },
          body: JSON.stringify({ credential: response.credential }),
        });
        await callbacksRef.current.onSuccess?.();
      } catch (err) {
        callbacksRef.current.onError?.(err.message || "Google Sign-In failed.");
      }
    };

    loadGsiScript()
      .then((gsi) => {
        if (cancelled || !gsi || !buttonRef.current) return;

        if (initializedGsiClientId !== clientId) {
          gsi.initialize({
            client_id: clientId,
            callback: (response) => activeGsiCredentialHandler?.(response),
          });
          initializedGsiClientId = clientId;
        }

        buttonRef.current.innerHTML = "";
        gsi.renderButton(buttonRef.current, {
          theme: "outline",
          size: "large",
          width: 280,
          text: "signin_with",
        });
      })
      .catch((err) => {
        if (!cancelled) {
          callbacksRef.current.onError?.(err.message || "Google Sign-In failed.");
        }
      });

    return () => {
      cancelled = true;
    };
  }, [clientId]);

  if (!clientId) return null;

  return <div ref={buttonRef} className="google-signin-wrapper" />;
}

function parseSummaryContent(summary = "") {
  const matches = summary.match(URL_REGEX) || [];
  const url = matches[0] || "";
  const cleanedText = summary
    .replace(URL_REGEX, "")
    .replace(/\s*\|\s*$/g, "")
    .replace(/:\s*$/g, "")
    .trim();
  return { text: cleanedText, url };
}

function formatSourceLabel(sourceName) {
  if (sourceName === "open_meteo") return "Open-Meteo · Weather";
  if (sourceName === "frankfurter") return "Frankfurter · FX";
  if (sourceName === "news") return "Google News RSS";
  return sourceName;
}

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
  }, [loadSignals, filters]);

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
    return false;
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
        <p className="loading-text">Loading Supply &amp; Market Tracker Hub...</p>
      </main>
    );
  }

  if (!user) {
    return (
      <main className="auth-page">
        <div className="auth-card">
          <div className="auth-brand">
            <div className="brand-mark">SM</div>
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

          <div className="auth-divider">
            <span>or</span>
          </div>

          <GoogleSignInButton
            onError={(msg) => setLoginError(msg)}
            onSuccess={async () => {
              setLoginError("");
              await loadSession();
            }}
          />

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
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand-row">
            <div className="brand-mark brand-mark-sm">SM</div>
            <div>
              <h1 className="brand-title">Supply &amp; Market Tracker Hub</h1>
              <p className="brand-meta">{user.organisation_name}</p>
            </div>
          </div>

          <div className="topbar-actions">
            <span className="role-pill">{user.role}</span>
            <span className="user-handle">{user.username}</span>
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
          <div className="stat-card stat-indigo">
            <div className="stat-label">Visible Signals</div>
            <div className="stat-value">{stats.total}</div>
          </div>
          <div className="stat-card stat-rose">
            <div className="stat-label">High Risk</div>
            <div className="stat-value stat-value-high">{stats.high}</div>
          </div>
          <div className="stat-card stat-amber">
            <div className="stat-label">Medium Risk</div>
            <div className="stat-value stat-value-medium">{stats.medium}</div>
          </div>
          <div className="stat-card stat-teal">
            <div className="stat-label">Total Notes</div>
            <div className="stat-value stat-value-notes">{stats.notesTotal}</div>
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
            <option value="news">Google News RSS</option>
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
              const { text: summaryText, url: articleUrl } = parseSummaryContent(sig.summary);
              const isNews = sig.source_name === "news";

              return (
                <article
                  key={sig.id}
                  className={`signal-card risk-border-${sig.risk_level || "LOW"}`}
                >
                  <div className="signal-header">
                    <div className="signal-heading-col">
                      <h2 className="signal-title">{sig.title}</h2>
                      <div className="signal-meta">
                        <span className={`badge badge-source source-${sig.source_name}`}>
                          {formatSourceLabel(sig.source_name)}
                        </span>
                        {sig.team_name && (
                          <span className="team-tag">{sig.team_name}</span>
                        )}
                        {sig.assigned_to_username && (
                          <span className="assignee-tag">
                            Assigned: {sig.assigned_to_username}
                          </span>
                        )}
                      </div>
                    </div>
                    <span className={`badge badge-${sig.risk_level}`}>{sig.risk_level}</span>
                  </div>

                  <div className="signal-body">
                    {summaryText && <p className="signal-summary">{summaryText}</p>}
                    {articleUrl && (
                      <a
                        href={articleUrl}
                        target="_blank"
                        rel="noreferrer"
                        className="article-link"
                      >
                        Read source article ↗
                      </a>
                    )}
                  </div>

                  <div className="signal-footer">
                    <div className="signal-chips">
                      {isNews ? (
                        <span className="metric-chip metric-chip-news">Headline Feed</span>
                      ) : (
                        sig.metric_value !== null &&
                        sig.metric_value !== undefined && (
                          <span className="metric-chip">Metric: {sig.metric_value}</span>
                        )
                      )}
                    </div>

                    <div className="inline-controls">
                      {editable && (
                        <select
                          className="select select-compact"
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
                        <p className="notes-empty">No notes yet.</p>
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