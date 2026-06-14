import { useNavigate } from "react-router-dom";
import { useJobs } from "../hooks/useData";
import { Badge, Button, Card, Icon, PageHeader } from "../components/ui";
import { formatDateTime, statusTone } from "../lib/utils";

export function HistoryPage() {
  const navigate = useNavigate();
  const jobsQuery = useJobs(5, 10000);
  const jobs = jobsQuery.data ?? [];

  return (
    <div className="page-stack">
      <PageHeader
        title="Generation History"
        description="Review the latest solver runs, compare metrics, and access past timetables."
        actions={
          <Button icon={<Icon name="spark" />} onClick={() => navigate("/admin/generate")}>
            New Run
          </Button>
        }
      />
      <Card>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Run Date</th>
                <th>Status</th>
                <th>Score (Objective)</th>
                <th>Gap Slots</th>
                <th>Warnings / Violations</th>
                <th style={{ textAlign: "right" }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {jobs.map((job) => {
                const objective = job.solver_stats?.objective_value ?? "-";
                const gapSlots = job.solver_stats?.student_idle_gap_slots ?? "-";
                return (
                  <tr key={job.id}>
                    <td>{formatDateTime(job.created_at)}</td>
                    <td><Badge tone={statusTone(job.status)}>{job.status}</Badge></td>
                    <td>{String(objective)}</td>
                    <td>{String(gapSlots)}</td>
                    <td>{job.warning_count}</td>
                    <td style={{ textAlign: "right" }}>
                      <div style={{ display: "inline-flex", gap: "0.5rem" }}>
                        <Button 
                          tone="ghost" 
                          onClick={() => navigate(`/admin/jobs/${job.id}/progress`)}
                        >
                          Logs
                        </Button>
                        <Button 
                          tone="secondary" 
                          disabled={!job.export_available}
                          onClick={() => navigate(`/admin/jobs/${job.id}/results/sections`)}
                        >
                          View Timetable
                        </Button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          {jobs.length === 0 && !jobsQuery.isLoading && (
            <div style={{ padding: '2rem', textAlign: 'center', color: '#64748b' }}>
              <p>No generation runs found for this session.</p>
            </div>
          )}
        </div>
      </Card>
    </div>
  );
}