import { useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";

import { useAuth } from "../auth";
import { Button, Card, Icon } from "../components/ui";
import { consumeSessionNotice } from "../lib/session";
import { summarizeError } from "../lib/utils";

export function LoginPage() {
  const { state, user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("admin@demo.local");
  const [password, setPassword] = useState("demo-admin");
  const [selectedRole, setSelectedRole] = useState<"admin" | "teacher">("admin");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice] = useState<string | null>(() => consumeSessionNotice());

  if (state === "authed") {
    return <Navigate to={user?.role === "FACULTY" ? "/teacher/dashboard" : "/admin/dashboard"} replace />;
  }

  function selectRole(role: "admin" | "teacher") {
    setSelectedRole(role);
    if (role === "admin") {
      setEmail("admin@demo.local");
      setPassword("demo-admin");
      return;
    }
    setEmail("teacher@demo.local");
    setPassword("demo-teacher");
  }

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const user = await login(email, password);
      const fallback = user.role === "FACULTY" ? "/teacher/dashboard" : "/admin/dashboard";
      navigate((location.state as { from?: string } | undefined)?.from ?? fallback, {
        replace: true,
      });
    } catch (err) {
      setError(summarizeError(err));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="login-page">
      <section className="login-hero">
        <div className="login-hero-grid" />
        <div className="login-hero-copy">
          <span className="login-hero-label">NEP 2020 Timetable Workspace</span>
          <h1>Plan one academic session at a time, with cleaner data and calmer scheduling.</h1>
          <p>
            Build each semester from structured Excel templates, generate solver-backed timetables,
            and give faculty a portal that feels deliberate instead of improvised.
          </p>
          <div className="login-hero-badges">
            <span className="hero-badge">Session-based imports</span>
            <span className="hero-badge">Teacher portal</span>
            <span className="hero-badge">Excel templates</span>
          </div>
          <div className="login-proof-grid">
            <div className="login-proof-card">
              <strong>5</strong>
              <span>bulk import templates</span>
            </div>
            <div className="login-proof-card">
              <strong>2</strong>
              <span>role-specific workspaces</span>
            </div>
            <div className="login-proof-card">
              <strong>1</strong>
              <span>active session at a time</span>
            </div>
          </div>
        </div>
      </section>

      <section className="login-panel">
        <Card className="login-card">
          <div className="login-card-header">
            <h2>Welcome back</h2>
            <p>Choose your role to unlock the right workspace.</p>
          </div>

          <div className="role-picker">
            <button
              type="button"
              className={`role-card ${selectedRole === "admin" ? "role-card-active" : ""}`}
              onClick={() => selectRole("admin")}
            >
              <Icon name="dashboard" />
              <strong>College Admin</strong>
              <span>Create sessions, import Excel, generate, review results</span>
            </button>
            <button
              type="button"
              className={`role-card ${selectedRole === "teacher" ? "role-card-active" : ""}`}
              onClick={() => selectRole("teacher")}
            >
              <Icon name="users" />
              <strong>Faculty Member</strong>
              <span>View your weekly timetable and workload</span>
            </button>
          </div>

          <div className="login-hint">
            <strong>{selectedRole === "admin" ? "Demo admin" : "Demo teacher"}</strong>
            <span>
              {selectedRole === "admin"
                ? "admin@demo.local / demo-admin"
                : "teacher@demo.local / demo-teacher"}
            </span>
          </div>

          <form className="login-form" onSubmit={handleSubmit}>
            {notice ? <div className="inline-note">{notice}</div> : null}
            <div className="field">
              <label>Email address</label>
              <input value={email} onChange={(event) => setEmail(event.target.value)} type="email" />
            </div>
            <div className="field">
              <label>Password</label>
              <input
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                type="password"
              />
            </div>
            {error ? <div className="form-error-banner">{error}</div> : null}
            <Button type="submit" disabled={submitting} icon={<Icon name="check" />}>
              {submitting ? "Signing in..." : selectedRole === "admin" ? "Sign in as Admin" : "Sign in as Teacher"}
            </Button>
            <div className="login-form-footer">
              Active sessions, imports, and timetable views stay within the same local workspace.
            </div>
          </form>
        </Card>
      </section>
    </div>
  );
}
