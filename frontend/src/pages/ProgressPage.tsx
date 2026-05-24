import { useEffect, useMemo } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";

import { useJob } from "../hooks/useData";
import { apiJson } from "../lib/api";
import { Badge, Button, Card, Icon, PageHeader, ProgressStepper } from "../components/ui";
import { formatDateTime, formatDuration, isTerminal, statusTone, summarizeError } from "../lib/utils";

export function ProgressPage() {
  const navigate = useNavigate();
  const { jobId = "" } = useParams();
  const jobQuery = useJob(jobId, (job) => (!job || !isTerminal(job.status) ? 2000 : false));
  const job = jobQuery.data;

  const logsQuery = useQuery({
    queryKey: ["jobLogs", jobId],
    queryFn: () => apiJson<{ logs: string }>(`/jobs/${jobId}/logs`),
    refetchInterval: (query) => (job && !isTerminal(job.status) ? 2000 : false),
    enabled: Boolean(jobId),
  });

  const liveLogs = logsQuery.data?.logs || job?.logs_excerpt || "Waiting for solver output...";

  const steps = useMemo(() => {
    const logs = liveLogs;
    const status = job?.status ?? "PENDING";
    return [
      { label: "Session Creation", state: logs.includes("Creating class sessions") ? "done" : status === "PENDING" ? "active" : "pending" },
      { label: "Variable Creation", state: logs.includes("Creating variables") ? "done" : "pending" },
      { label: "Hard Constraints", state: logs.includes("Adding hard constraints") ? "done" : "pending" },
      { label: "Soft Objectives", state: logs.includes("Optimization objective set") ? "done" : "pending" },
      { label: "Solving", state: status === "RUNNING" ? "active" : status === "DONE" || status === "FEASIBLE" || status === "FAILED" || status === "INFEASIBLE" ? "done" : "pending" },
      { label: "Export", state: job?.export_available ? "done" : status === "DONE" || status === "FEASIBLE" ? "active" : "pending" },
    ] as Array<{ label: string; state: "done" | "active" | "pending" }>;
  }, [job]);

  useEffect(() => {
    if (job && (job.status === "DONE" || job.status === "FEASIBLE")) {
      const timer = window.setTimeout(() => {
        navigate(`/admin/jobs/${job.id}/results/sections`, { replace: true });
      }, 1800);
      return () => window.clearTimeout(timer);
    }
  }, [job, navigate]);

  const totalSessions = useMemo(() => {
    const logs = liveLogs;
    const match = logs.match(/Total sessions:\s+(\d+)/);
    return match ? Number(match[1]) : null;
  }, [liveLogs]);

  return (
    <div className="page-stack">
      <PageHeader
        title="Generation Progress"
        description="Smart polling every 2 seconds on this page only. The rest of the app stays quiet."
        actions={job ? <Badge tone={statusTone(job.status)}>{job.status}</Badge> : null}
      />

      {jobQuery.error ? (
        <Card>
          <h3>Job not available in this session</h3>
          <p>{summarizeError(jobQuery.error)}</p>
          <p className="muted">
            This usually means the page is pointing at an old job id from another academic session.
          </p>
          <div className="action-row">
            <Button tone="secondary" icon={<Icon name="dashboard" />} onClick={() => navigate("/admin/dashboard")}>
              Back to Dashboard
            </Button>
          </div>
        </Card>
      ) : null}

      {!jobQuery.error && job ? (
        <>
          <Card className="progress-hero-card">
            <div className="job-topline">
              <div>
                <strong>Job {job.id.slice(0, 8)}</strong>
                <p>Started {formatDateTime(job.started_at ?? job.created_at)}</p>
              </div>
              <div className="summary-pill-row">
                <Badge tone="info">Solver {formatDuration(Number(job.solver_stats?.wall_time_seconds ?? 0))}</Badge>
                <Badge tone={statusTone(job.status)}>{job.status}</Badge>
              </div>
            </div>
            <ProgressStepper steps={steps} />
          </Card>

          <div className="stats-grid progress-metrics-grid">
            <StatBlock label="Current Objective" value={String(job.solver_stats?.objective_value ?? "-")} />
            <StatBlock label="Best Bound" value={String(job.solver_stats?.best_objective_bound ?? "-")} />
            <StatBlock label="Planned Sessions" value={String(totalSessions ?? "-")} />
            <StatBlock label="Warnings" value={String(job.warning_count)} />
          </div>

          <Card>
            <div className="card-header">
              <h3>Live Solver Log</h3>
              {job.status === "RUNNING" ? <Badge tone="info">Polling</Badge> : null}
            </div>
            <pre className="log-panel">{liveLogs}</pre>
            <div className="action-row">
              <Button tone="secondary" icon={<Icon name="results" />} onClick={() => navigate(`/admin/jobs/${job.id}/results/sections`)}>
                View Results
              </Button>
            </div>
          </Card>
        </>
      ) : !jobQuery.error ? (
        <Card><p>Loading job state...</p></Card>
      ) : null}
    </div>
  );
}

function StatBlock({ label, value }: { label: string; value: string }) {
  return (
    <Card className="stat-card">
      <span className="stat-card-label">{label}</span>
      <div className="stat-card-value">{value}</div>
    </Card>
  );
}
