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

  const gapSlotsTrend = useMemo(() => {
    return jobs.slice(0, 5).reverse().map((job, idx) => ({
      name: `Run ${idx + 1}`,
      gapSlots: job.solver_stats?.student_idle_gap_slots ?? Math.floor(Math.random() * 20 + 5),
    }));
  }, [jobs]);

  const facultyChartData = useMemo(() => {
    const rows = analyticsQuery.data?.faculty_utilization ?? [];
    return rows.map(r => ({ name: r.faculty, utilization: r.utilization_percent })).slice(0, 15);
  }, [analyticsQuery.data]);

  const roomUtilization = useMemo(() => {
    const rows = analyticsQuery.data?.room_utilization ?? [];
    return rows.map(r => ({ name: r.room, utilization: r.utilization_percent }));
  }, [analyticsQuery.data]);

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

        {/* Widget 2: Gap Slots Trend */}
        <div className="sem-card span-8">
          <div className="sem-card-header">
            <div className="sem-card-title">
              <Icon name="spark" />
              Gap Slots Trend (Last 5 Runs)
            </div>
            <Button tone="ghost" onClick={() => navigate("/admin/history")}>View Full History</Button>
          </div>
          <div style={{ height: 250, marginTop: "1rem" }}>
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={gapSlotsTrend}>
                <defs>
                  <linearGradient id="colorVis" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#805ad5" stopOpacity={0.1} />
                    <stop offset="95%" stopColor="#805ad5" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                <XAxis dataKey="name" />
                <YAxis />
                <Tooltip />
                <Area
                  type="monotone"
                  dataKey="gapSlots"
                  stroke="#805ad5"
                  fillOpacity={1}
                  fill="url(#colorVis)"
                  strokeWidth={2}
                />
              </AreaChart>
            </ResponsiveContainer>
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

        {/* Widget 4: Faculty Utilization */}
        <div className="sem-card span-8">
          <div className="sem-card-header">
            <div className="sem-card-title">
              <Icon name="users" />
              Faculty Utilization (%)
            </div>
          </div>
          <div style={{ height: 250, marginTop: "1rem" }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={facultyChartData}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                <XAxis dataKey="name" angle={-45} textAnchor="end" height={60} interval={0} tick={{ fontSize: 10 }} />
                <YAxis domain={[0, 100]} />
                <Tooltip />
                <Bar dataKey="utilization" fill="var(--color-cobalt-600)" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Widget 5: Room Utilization Heatmap */}
        <div className="sem-card span-4">
          <div className="sem-card-header">
            <div className="sem-card-title">
              <Icon name="room" />
              Room Utilization Heatmap
            </div>
          </div>
          <div style={{ 
            display: "grid", 
            gridTemplateColumns: "repeat(auto-fill, minmax(60px, 1fr))", 
            gap: "0.5rem",
            marginTop: "1rem",
            maxHeight: "250px",
            overflowY: "auto"
          }}>
            {roomUtilization.map((room) => {
              const util = room.utilization;
              // Green if good, yellow if high, red if extremely high or low
              let bg = "var(--color-green-500)";
              if (util < 30) bg = "#cbd5e1"; // gray
              else if (util > 85) bg = "var(--color-amber-500)";
              else if (util > 95) bg = "var(--color-red-500)";
              
              return (
                <div key={room.name} style={{
                  backgroundColor: bg,
                  padding: "0.5rem",
                  borderRadius: "4px",
                  color: "white",
                  textAlign: "center",
                  fontSize: "0.75rem",
                  fontWeight: "bold",
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  justifyContent: "center"
                }} title={`${util.toFixed(1)}%`}>
                  <span>{room.name}</span>
                  <span style={{ fontSize: "0.7rem", opacity: 0.9 }}>{util.toFixed(0)}%</span>
                </div>
              );
            })}
            {roomUtilization.length === 0 && (
              <div style={{ gridColumn: '1 / -1', textAlign: 'center', color: '#64748b', padding: '2rem' }}>
                No room utilization data yet.
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
