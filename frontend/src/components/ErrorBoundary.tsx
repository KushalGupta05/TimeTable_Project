import { Component, type ErrorInfo, type PropsWithChildren } from "react";

import { clearSession } from "../lib/session";

interface ErrorBoundaryState {
  error: Error | null;
}

export class AppErrorBoundary extends Component<PropsWithChildren, ErrorBoundaryState> {
  state: ErrorBoundaryState = { error: null };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { error };
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo): void {
    console.error("Unhandled frontend error", error, errorInfo);
  }

  handleRecover = () => {
    // If auth/session state corrupted the React tree, clear it first so the next load
    // re-enters the app with a fresh token and academic-session selection.
    clearSession("invalid");
    window.location.assign("/login");
  };

  render() {
    if (!this.state.error) {
      return this.props.children;
    }

    return (
      <div className="app-error-shell">
        <section className="card app-error-card">
          <span className="eyebrow">Recovery</span>
          <h1>We lost the current session state.</h1>
          <p>
            The safest recovery is to clear the stale job and sign-in context, then return to
            the login screen.
          </p>
          <div className="action-row">
            <button type="button" className="btn btn-primary" onClick={this.handleRecover}>
              Return to Login
            </button>
            <button type="button" className="btn btn-secondary" onClick={() => window.location.reload()}>
              Reload Page
            </button>
          </div>
        </section>
      </div>
    );
  }
}
