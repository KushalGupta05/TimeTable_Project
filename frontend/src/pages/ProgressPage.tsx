import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";

import { useJob } from "../hooks/useData";
import { apiJson } from "../lib/api";
import { Badge, Button, Card, Icon, PageHeader } from "../components/ui";
import { formatDateTime, formatDuration, isTerminal, statusTone, summarizeError } from "../lib/utils";

export function ProgressPage() {
  const navigate = useNavigate();
  const { jobId = "" } = useParams();
  const jobQuery = useJob(jobId, (job) => (!job || !isTerminal(job.status) ? 2000 : false));
  const job = jobQuery.data;

  const [elapsedMs, setElapsedMs] = useState(0);

  useEffect(() => {
    if (!job) return;
    if (job.status === "RUNNING" && job.started_at) {
      const startMs = new Date(job.started_at).getTime();
      // Calculate immediately
      setElapsedMs(Math.max(0, Date.now() - startMs));
      const interval = setInterval(() => {
        setElapsedMs(Math.max(0, Date.now() - startMs));
      }, 100);
      return () => clearInterval(interval);
    } else {
      setElapsedMs((job.solver_stats?.wall_time_seconds ?? 0) * 1000);
    }
  }, [job?.status, job?.started_at, job?.solver_stats?.wall_time_seconds]);

  const logsQuery = useQuery({
    queryKey: ["jobLogs", jobId],
    queryFn: () => apiJson<{ logs: string }>(`/jobs/${jobId}/logs`),
    refetchInterval: (query) => (job && !isTerminal(job.status) ? 2000 : false),
    enabled: Boolean(jobId),
  });

  const liveLogs = logsQuery.data?.logs || job?.logs_excerpt || "Waiting for solver output...";

  const { progress, stepName } = useMemo(() => {
    const logs = liveLogs;
    const status = job?.status ?? "PENDING";
    
    if (status === "PENDING") return { progress: 0, stepName: "Starting..." };
    if (status === "DONE" || status === "FEASIBLE") return { progress: 100, stepName: "Saving results" };
    if (status === "FAILED" || status === "INFEASIBLE") return { progress: 100, stepName: "Failed" };
    
    // RUNNING states
    if (logs.includes("LLM evaluating") || logs.includes("Evaluating")) {
      return { progress: 60, stepName: "Step 2: LLM evaluating" };
    }
    if (logs.includes("Saving") || logs.includes("Export")) {
      return { progress: 90, stepName: "Step 3: Saving results" };
    }
    
    // Default generating
    return { progress: 20, stepName: "Step 1: Generating candidates" };
  }, [liveLogs, job?.status]);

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
                <Badge tone="info">Solver {formatDuration(elapsedMs / 1000)}</Badge>
                <Badge tone={statusTone(job.status)}>{job.status}</Badge>
              </div>
            </div>
            
            <div style={{ marginTop: '2rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.5rem' }}>
                <strong>{stepName}</strong>
                <span>{progress}%</span>
              </div>
              <div style={{ width: '100%', height: '12px', backgroundColor: '#e2e8f0', borderRadius: '6px', overflow: 'hidden' }}>
                <div style={{ width: `${progress}%`, height: '100%', backgroundColor: '#3b82f6', transition: 'width 0.5s ease-in-out' }} />
              </div>
            </div>
            
            {job.status === "RUNNING" && (
              <div className="action-row" style={{ marginTop: '1.5rem' }}>
                <Button tone="danger" onClick={() => navigate("/admin/dashboard")}>
                  Cancel Generation
                </Button>
              </div>
            )}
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
              <Button 
                tone="secondary" 
                icon={<Icon name="results" />} 
                onClick={() => navigate(`/admin/jobs/${job.id}/results/sections`)}
                disabled={!job.export_available && job.status !== "DONE" && job.status !== "FEASIBLE"}
              >
                {job.status === "RUNNING" ? "Results Coming Soon..." : "View Results"}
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
