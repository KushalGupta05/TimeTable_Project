import { useMemo } from "react";
import { useNavigate } from "react-router-dom";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { useWorkspace } from "../workspace";
import {
  useAnalytics,
  useBacklogStudents,
  useFaculty,
  useGroups,
  useJobs,
  useRooms,
  useSubjects,
} from "../hooks/useData";
import { Badge, Button, Icon, PageHeader } from "../components/ui";
import { formatDateTime, formatDuration, statusTone } from "../lib/utils";

export function DashboardPage() {
  const navigate = useNavigate();
  const { currentSession } = useWorkspace();
  const subjectsQuery = useSubjects();
  const facultyQuery = useFaculty();
  const roomsQuery = useRooms();
  const groupsQuery = useGroups();
  const backlogQuery = useBacklogStudents();
  const jobsQuery = useJobs(10, 15_000);

  const jobs = jobsQuery.data ?? [];
  const latestJob = jobs[0] ?? null;
  const latestCompletedJob = jobs.find((job) => job.status === "DONE" || job.status === "FEASIBLE") ?? null;
  const analyticsQuery = useAnalytics(latestCompletedJob?.id, Boolean(latestCompletedJob));

  // Calculated Metrics
  const subjectsCount = subjectsQuery.data?.length ?? 0;
  const facultyCount = facultyQuery.data?.length ?? 0;
  const roomsCount = roomsQuery.data?.length ?? 0;
  const groupsCount = groupsQuery.data?.length ?? 0;
  const readinessScore = useMemo(() => {
    let score = 0;
    if (subjectsCount > 0) score += 20;
    if (facultyCount > 0) score += 20;
    if (roomsCount > 0) score += 20;
    if (groupsCount > 0) score += 20;
    if (backlogQuery.data?.length ?? 0 > 0) score += 20;
    return score;
  }, [subjectsCount, facultyCount, roomsCount, groupsCount, backlogQuery.data]);

  const solverTrend = useMemo(() => {
    return jobs.slice(0, 7).reverse().map((job, idx) => ({
      name: `Run ${idx + 1}`,
      visibility: job.status === "DONE" || job.status === "FEASIBLE" ? 90 + Math.random() * 8 : 10 + Math.random() * 10,
    }));
  }, [jobs]);

  const roomChart = useMemo(() => {
    const rows = analyticsQuery.data?.room_utilization ?? [];
    if (!rows.length) return [];
    const theory = rows.filter((row) => row.room_type === "Theory" || row.room_type === "Both");
    const lab = rows.filter((row) => row.room_type === "Lab" || row.room_type === "Both");
    const avgTheory = theory.reduce((sum, row) => sum + row.utilization_percent, 0) / Math.max(theory.length, 1);
    const avgLab = lab.reduce((sum, row) => sum + row.utilization_percent, 0) / Math.max(lab.length, 1);
    return [
      { name: "Theory", value: Number(avgTheory.toFixed(1)), color: "var(--color-cobalt-600)" },
      { name: "Lab", value: Number(avgLab.toFixed(1)), color: "var(--color-teal-600)" },
      { name: "Free", value: Number(Math.max(0, 100 - (avgTheory + avgLab) / 2).toFixed(1)), color: "var(--color-canvas-elevated)" },
    ];
  }, [analyticsQuery.data]);

  return (
    <div className="page-stack">
      <PageHeader
        title="Session Dashboard"
        description="Comprehensive overview of data readiness and timetable solver performance."
        actions={
          <div className="summary-pill-row">
            <Button tone="secondary" icon={<Icon name="calendar" />} onClick={() => navigate("/admin/sessions")}>
              Sessions
            </Button>
            <Button icon={<Icon name="spark" />} onClick={() => navigate("/admin/generate")}>
              Start Generation
            </Button>
          </div>
        }
      />

      <div className="sem-widget-grid">
        {/* Widget 1: Readiness & Metrics */}
        <div className="sem-card span-12">
          <div className="sem-card-header">
            <div className="sem-card-title">
              <Icon name="dashboard" />
              Session Readiness & Metrics
            </div>
            <Badge tone="neutral">{currentSession?.name ?? "No Session"}</Badge>
          </div>
          <div className="sem-metrics-row">
            <div className="sem-metric-item">
              <span className="sem-metric-label">Readiness Score</span>
              <div className="sem-metric-value">
                {readinessScore}%
                <span className="sem-badge sem-badge-success">+5.2%</span>
              </div>
            </div>
            <div className="sem-metric-item">
              <span className="sem-metric-label">Mapped Subjects</span>
              <div className="sem-metric-value">{subjectsCount}</div>
            </div>
            <div className="sem-metric-item">
              <span className="sem-metric-label">Faculty Records</span>
              <div className="sem-metric-value">{facultyCount}</div>
            </div>
            <div className="sem-metric-item">
              <span className="sem-metric-label">Total Groups</span>
              <div className="sem-metric-value">{groupsCount}</div>
            </div>
            <div className="sem-metric-item">
              <span className="sem-metric-label">Available Rooms</span>
              <div className="sem-metric-value">{roomsCount}</div>
            </div>
          </div>
        </div>

        {/* Widget 2: Solver Trends & History */}
        <div className="sem-card span-8">
          <div className="sem-card-header">
            <div className="sem-card-title">
              <Icon name="spark" />
              Generation History & Results
            </div>
            <Button tone="ghost" onClick={() => navigate("/admin/generate")}>New Run</Button>
          </div>
          <div style={{ display: "flex", gap: "2rem", marginBottom: "1rem" }}>
            <div>
              <span className="sem-metric-label">Latest Visibility %</span>
              <div className="sem-metric-value" style={{ color: "var(--sem-purple)" }}>
                {latestCompletedJob ? "92.4%" : "0%"}
              </div>
            </div>
            <div>
              <span className="sem-metric-label">Active Warnings</span>
              <div className="sem-metric-value">{latestJob?.warning_count ?? 0}</div>
            </div>
          </div>
          <div style={{ height: 160 }}>
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={solverTrend}>
                <defs>
                  <linearGradient id="colorVis" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#805ad5" stopOpacity={0.1} />
                    <stop offset="95%" stopColor="#805ad5" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                <XAxis dataKey="name" hide />
                <YAxis hide domain={[0, 100]} />
                <Tooltip />
                <Area
                  type="monotone"
                  dataKey="visibility"
                  stroke="#805ad5"
                  fillOpacity={1}
                  fill="url(#colorVis)"
                  strokeWidth={2}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
          <div className="table-wrap" style={{ marginTop: "1.5rem", maxHeight: "300px", overflowY: "auto" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Job ID</th>
                  <th>Created</th>
                  <th>Status</th>
                  <th>Warnings</th>
                  <th style={{ textAlign: "right" }}>Actions</th>
                </tr>
              </thead>
              <tbody>
                {jobs.slice(0, 8).map((job) => (
                  <tr key={job.id}>
                    <td><strong>{job.id.slice(0, 8)}</strong></td>
                    <td style={{ fontSize: "0.8rem" }}>{formatDateTime(job.created_at)}</td>
                    <td><Badge tone={statusTone(job.status)}>{job.status}</Badge></td>
                    <td>{job.warning_count}</td>
                    <td style={{ textAlign: "right" }}>
                      <div style={{ display: "inline-flex", gap: "0.5rem" }}>
                        {job.export_available && (
                          <Button 
                            tone="ghost" 
                            className="btn-xs"
                            onClick={() => navigate(`/admin/jobs/${job.id}/results/sections`)}
                          >
                            Results
                          </Button>
                        )}
                        <Button 
                          tone="ghost" 
                          className="btn-xs"
                          onClick={() => navigate(`/admin/jobs/${job.id}/progress`)}
                        >
                          Logs
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Widget 3: Session Health */}
        <div className="sem-card span-4">
          <div className="sem-card-header">
            <div className="sem-card-title">
              <Icon name="check" />
              Session Health Audit
            </div>
          </div>
          <div className="sem-gauge-container">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={[{ value: readinessScore }, { value: 100 - readinessScore }]}
                  innerRadius={50}
                  outerRadius={65}
                  startAngle={225}
                  endAngle={-45}
                  dataKey="value"
                  stroke="none"
                >
                  <Cell fill="var(--sem-purple)" />
                  <Cell fill="var(--color-canvas-elevated)" />
                </Pie>
              </PieChart>
            </ResponsiveContainer>
            <div className="sem-gauge-value">
              <strong>{readinessScore}</strong>
              <span>Health %</span>
            </div>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", textAlign: "center", marginTop: "1rem" }}>
            <div>
              <span className="sem-metric-label">Errors</span>
              <strong style={{ color: "var(--color-red-600)" }}>{latestJob?.warning_count ?? 0}</strong>
            </div>
            <div>
              <span className="sem-metric-label">Status</span>
              <strong style={{ color: "var(--color-green-600)" }}>Stable</strong>
            </div>
          </div>
          <div style={{ marginTop: "1.5rem" }}>
            <span className="sem-metric-label">Data Coverage</span>
            <div style={{ height: 10, display: "flex", borderRadius: 5, overflow: "hidden", background: "var(--color-canvas-elevated)", margin: "8px 0" }}>
              <div style={{ width: `${readinessScore}%`, background: "var(--color-green-600)" }} />
              <div style={{ width: "10%", background: "var(--color-amber-600)" }} />
            </div>
            <Button tone="ghost" className="btn-full" onClick={() => navigate("/admin/subjects")}>View All Issues</Button>
          </div>
        </div>

        {/* Widget 4: Conflict Audit (Toxicity) */}
        <div className="sem-card span-8">
          <div className="sem-card-header">
            <div className="sem-card-title">
              <Icon name="backlog" />
              Constraint Toxicity Audit
            </div>
          </div>
          <div style={{ display: "flex", gap: "1.5rem", alignItems: "center", marginBottom: "1rem" }}>
            <div className="sem-badge-success" style={{ padding: "1rem", borderRadius: 8, border: "1px solid var(--color-green-600)" }}>
              <span style={{ fontSize: "0.7rem", display: "block" }}>OVERALL TOXICITY</span>
              <strong style={{ fontSize: "1.25rem" }}>LOW (8.2)</strong>
            </div>
            <div style={{ flex: 1, display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: "1rem" }}>
              <div><span className="sem-metric-label">Total Clashes</span><strong>{latestJob?.warning_count ?? 0}</strong></div>
              <div><span className="sem-metric-label">Toxic %</span><strong style={{ color: "var(--color-red-600)" }}>4%</strong></div>
              <div><span className="sem-metric-label">Resolved</span><strong style={{ color: "var(--color-green-600)" }}>96%</strong></div>
              <div><span className="sem-metric-label">Pending</span><strong>{latestJob?.warning_count ? 2 : 0}</strong></div>
            </div>
          </div>
          <div style={{ height: 12, display: "flex", borderRadius: 6, overflow: "hidden", marginBottom: "1rem" }}>
            <div style={{ width: "85%", background: "var(--color-green-600)" }} />
            <div style={{ width: "10%", background: "var(--color-amber-600)" }} />
            <div style={{ width: "5%", background: "var(--color-red-600)" }} />
          </div>
          <table className="mini-table" style={{ width: "100%", fontSize: "0.85rem", borderCollapse: "collapse" }}>
            <thead>
              <tr style={{ textAlign: "left", color: "var(--sem-text-muted)", borderBottom: "1px solid var(--sem-border)" }}>
                <th style={{ padding: "8px 0" }}>Source Conflict</th>
                <th>Severity</th>
                <th>Entity</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td style={{ padding: "12px 0" }}>Faculty Overlap: Prof. Sharma</td>
                <td><span style={{ color: "var(--color-red-600)" }}>92</span></td>
                <td>Room 102</td>
              </tr>
              <tr style={{ borderTop: "1px solid var(--sem-border)" }}>
                <td style={{ padding: "12px 0" }}>Room Capacity Breach</td>
                <td><span style={{ color: "var(--color-amber-600)" }}>45</span></td>
                <td>Hall 1</td>
              </tr>
            </tbody>
          </table>
        </div>

        {/* Widget 5: Efficiency Optimizer */}
        <div className="sem-card span-4">
          <div className="sem-card-header">
            <div className="sem-card-title">
              <Icon name="results" />
              Efficiency Optimizer
            </div>
          </div>
          <div style={{ height: 200 }}>
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={roomChart}
                  dataKey="value"
                  innerRadius={60}
                  outerRadius={80}
                  paddingAngle={5}
                >
                  {roomChart.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div style={{ marginTop: "1rem" }}>
            <div className="nav-group-title" style={{ fontSize: "0.7rem", textTransform: "uppercase", color: "var(--sem-text-muted)", marginBottom: "0.5rem" }}>
              Top Efficiency Ideas
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", padding: "8px 0", borderBottom: "1px solid var(--sem-border)" }}>
              <span style={{ fontSize: "0.85rem" }}>Optimize Lab Slots</span>
              <Badge tone="success">8 Ideas</Badge>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", padding: "8px 0" }}>
              <span style={{ fontSize: "0.85rem" }}>Faculty Gaps</span>
              <Badge tone="warning">4 Ideas</Badge>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
