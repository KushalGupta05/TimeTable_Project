import { useMemo } from "react";
import { useNavigate } from "react-router-dom";
import {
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
import { Badge, Button, Card, EmptyState, Icon, PageHeader, StatCard } from "../components/ui";
import { formatDateTime, formatDuration, statusTone } from "../lib/utils";

export function DashboardPage() {
  const navigate = useNavigate();
  const { currentSession } = useWorkspace();
  const subjectsQuery = useSubjects();
  const facultyQuery = useFaculty();
  const roomsQuery = useRooms();
  const groupsQuery = useGroups();
  const backlogQuery = useBacklogStudents();
  const jobsQuery = useJobs(8, 15_000);

  const jobs = jobsQuery.data ?? [];
  const latestJob = jobs[0] ?? null;
  const latestCompletedJob = jobs.find((job) => job.status === "DONE" || job.status === "FEASIBLE") ?? null;
  const analyticsQuery = useAnalytics(latestCompletedJob?.id, Boolean(latestCompletedJob));

  const readiness = useMemo(() => {
    const subjects = subjectsQuery.data ?? [];
    const faculty = facultyQuery.data ?? [];
    const rooms = roomsQuery.data ?? [];
    const groups = groupsQuery.data ?? [];
    const backlog = backlogQuery.data ?? [];

    return [
      {
        label: "Subject catalog",
        complete: subjects.length > 0,
        detail: subjects.length ? `${subjects.length} subjects ready` : "Upload subject template",
        action: "/admin/subjects",
      },
      {
        label: "Faculty roster",
        complete: faculty.length > 0,
        detail: faculty.length ? `${faculty.length} teachers mapped` : "Import faculty workbook",
        action: "/admin/faculty",
      },
      {
        label: "Room inventory",
        complete: rooms.length > 0,
        detail: rooms.length ? `${rooms.length} rooms available` : "Load room workbook",
        action: "/admin/rooms",
      },
      {
        label: "Student groups",
        complete: groups.length > 0 && groups.every((group) => group.subjects.length > 0),
        detail: groups.length ? `${groups.length} groups configured` : "Add group workbook",
        action: "/admin/groups",
      },
      {
        label: "Backlog support",
        complete: backlog.length > 0,
        detail: backlog.length ? `${backlog.length} backlog records` : "Optional but recommended",
        action: "/admin/backlog",
      },
    ];
  }, [subjectsQuery.data, facultyQuery.data, roomsQuery.data, groupsQuery.data, backlogQuery.data]);

  const facultyChart = useMemo(() => {
    const rows = analyticsQuery.data?.faculty_utilization ?? [];
    return [...rows]
      .sort((left, right) => right.utilization_percent - left.utilization_percent)
      .slice(0, 8);
  }, [analyticsQuery.data]);

  const roomChart = useMemo(() => {
    const rows = analyticsQuery.data?.room_utilization ?? [];
    if (!rows.length) {
      return [];
    }
    const theory = rows.filter((row) => row.room_type === "Theory" || row.room_type === "Both");
    const lab = rows.filter((row) => row.room_type === "Lab" || row.room_type === "Both");
    const avgTheory = theory.reduce((sum, row) => sum + row.utilization_percent, 0) / Math.max(theory.length, 1);
    const avgLab = lab.reduce((sum, row) => sum + row.utilization_percent, 0) / Math.max(lab.length, 1);
    const free = Math.max(0, 100 - (avgTheory + avgLab) / 2);
    return [
      { name: "Theory", value: Number(avgTheory.toFixed(1)), color: "#1d4ed8" },
      { name: "Lab", value: Number(avgLab.toFixed(1)), color: "#0f766e" },
      { name: "Free", value: Number(free.toFixed(1)), color: "#cbd5e1" },
    ];
  }, [analyticsQuery.data]);

  return (
    <div className="page-stack">
      <PageHeader
        title="Admin Dashboard"
        description="A cleaner overview of the active session, data readiness, and the latest generation status."
        actions={
          <div className="summary-pill-row">
            <Button tone="secondary" icon={<Icon name="calendar" />} onClick={() => navigate("/admin/sessions")}>
              Manage Sessions
            </Button>
            <Button icon={<Icon name="spark" />} onClick={() => navigate("/admin/generate")}>
              Generate Timetable
            </Button>
          </div>
        }
      />

      <div className="dashboard-hero">
        <div className="dashboard-hero-copy">
          <span className="eyebrow">Active Academic Session</span>
          <strong>{currentSession?.name ?? "No session selected"}</strong>
          <p>
            {currentSession
              ? `${currentSession.term} term | ${currentSession.academic_year} | session-scoped data imports`
              : "Create and activate a session to keep each semester's data cleanly separated."}
          </p>
        </div>
        <div className="dashboard-hero-meta">
          {latestJob ? <Badge tone={statusTone(latestJob.status)}>{latestJob.status}</Badge> : <Badge tone="neutral">No jobs yet</Badge>}
          <Button tone="ghost" icon={<Icon name="upload" />} onClick={() => navigate("/admin/subjects")}>
            Start Imports
          </Button>
        </div>
      </div>

      <div className="dashboard-signal-grid">
        <Card className="dashboard-signal-card">
          <span className="stat-card-label">Imported records</span>
          <strong>{(subjectsQuery.data?.length ?? 0) + (facultyQuery.data?.length ?? 0) + (roomsQuery.data?.length ?? 0) + (groupsQuery.data?.length ?? 0)}</strong>
          <p className="muted">Across subjects, faculty, rooms, and groups in the current session.</p>
        </Card>
        <Card className="dashboard-signal-card">
          <span className="stat-card-label">Generation status</span>
          <strong>{latestJob?.status ?? "Not started"}</strong>
          <p className="muted">The latest solver run is always tied to the selected session.</p>
        </Card>
        <Card className="dashboard-signal-card">
          <span className="stat-card-label">Backlog coverage</span>
          <strong>{backlogQuery.data?.length ?? 0}</strong>
          <p className="muted">Students with explicit support rows ready for clash-aware placement.</p>
        </Card>
      </div>

      <div className="stats-grid">
        <StatCard label="Subjects" value={subjectsQuery.data?.length ?? 0} icon={<Icon name="book" />} />
        <StatCard label="Faculty" value={facultyQuery.data?.length ?? 0} icon={<Icon name="users" />} />
        <StatCard label="Rooms" value={roomsQuery.data?.length ?? 0} icon={<Icon name="room" />} />
        <StatCard label="Groups" value={groupsQuery.data?.length ?? 0} icon={<Icon name="groups" />} />
      </div>

      <div className="grid-2">
        <Card>
          <div className="card-header">
            <h3>Session Readiness</h3>
            <span className="muted">Everything below should be green before you generate.</span>
          </div>
          <div className="checklist">
            {readiness.map((item) => (
              <button key={item.label} className="checklist-card" onClick={() => navigate(item.action)}>
                <div className="checklist-copy">
                  <Badge tone={item.complete ? "success" : "warning"}>
                    {item.complete ? "Ready" : "Needs input"}
                  </Badge>
                  <strong>{item.label}</strong>
                  <span>{item.detail}</span>
                </div>
                <Icon name={item.complete ? "check" : "upload"} />
              </button>
            ))}
          </div>
        </Card>

        <Card>
          <div className="card-header">
            <h3>Latest Generation</h3>
            {latestJob ? <Badge tone={statusTone(latestJob.status)}>{latestJob.status}</Badge> : null}
          </div>
          {latestJob ? (
            <div className="job-summary">
              <div className="job-summary-grid">
                <div>
                  <span>Created</span>
                  <strong>{formatDateTime(latestJob.created_at)}</strong>
                </div>
                <div>
                  <span>Solver time</span>
                  <strong>{formatDuration(Number(latestJob.solver_stats?.wall_time_seconds ?? 0))}</strong>
                </div>
                <div>
                  <span>Warnings</span>
                  <strong>{latestJob.warning_count}</strong>
                </div>
                <div>
                  <span>Job ID</span>
                  <strong>{latestJob.id.slice(0, 8)}</strong>
                </div>
              </div>
              <div className="action-row">
                <Button
                  tone="secondary"
                  icon={<Icon name="results" />}
                  onClick={() => navigate(`/admin/jobs/${latestJob.id}/results/sections`)}
                >
                  Results
                </Button>
                <Button
                  tone="ghost"
                  icon={<Icon name="clock" />}
                  onClick={() => navigate(`/admin/jobs/${latestJob.id}/progress`)}
                >
                  Progress
                </Button>
              </div>
            </div>
          ) : (
            <EmptyState
              title="No jobs yet"
              description="Upload the session data, verify readiness, and launch the first run from Generate."
              action={
                <Button icon={<Icon name="spark" />} onClick={() => navigate("/admin/generate")}>
                  Open Generate
                </Button>
              }
            />
          )}
        </Card>
      </div>

      <Card>
        <div className="card-header">
          <h3>Recent Generations</h3>
          <span className="muted">Saved timetable runs for the selected session.</span>
        </div>
        {jobs.length ? (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Job</th>
                  <th>Status</th>
                  <th>Created</th>
                  <th>Solver Time</th>
                  <th>Warnings</th>
                  <th>Saved</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {jobs.map((job) => (
                  <tr key={job.id}>
                    <td>{job.id.slice(0, 8)}</td>
                    <td>
                      <Badge tone={statusTone(job.status)}>{job.status}</Badge>
                    </td>
                    <td>{formatDateTime(job.created_at)}</td>
                    <td>{formatDuration(Number(job.solver_stats?.wall_time_seconds ?? 0))}</td>
                    <td>{job.warning_count}</td>
                    <td>{job.export_available ? "Yes" : "No"}</td>
                    <td className="row-actions">
                      {(job.status === "DONE" || job.status === "FEASIBLE") ? (
                        <Button
                          tone="ghost"
                          icon={<Icon name="results" />}
                          onClick={() => navigate(`/admin/jobs/${job.id}/results/sections`)}
                        >
                          Results
                        </Button>
                      ) : null}
                      <Button
                        tone="ghost"
                        icon={<Icon name="clock" />}
                        onClick={() => navigate(`/admin/jobs/${job.id}/progress`)}
                      >
                        Progress
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="muted">No saved jobs for this session yet.</p>
        )}
      </Card>

      <div className="grid-2">
        <Card>
          <div className="card-header">
            <h3>Faculty Utilization</h3>
            <span className="muted">Latest completed session run</span>
          </div>
          {facultyChart.length ? (
            <div className="chart-wrap">
              <ResponsiveContainer width="100%" height={320}>
                <BarChart data={facultyChart} layout="vertical" margin={{ top: 8, right: 24, left: 24, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis type="number" domain={[0, 100]} stroke="#64748b" />
                  <YAxis dataKey="faculty" type="category" width={130} stroke="#64748b" />
                  <Tooltip />
                  <Bar dataKey="utilization_percent" radius={[6, 6, 6, 6]}>
                    {facultyChart.map((row) => (
                      <Cell
                        key={row.faculty}
                        fill={row.status === "red" ? "#dc2626" : row.status === "amber" ? "#d97706" : "#0f766e"}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <p className="muted">Faculty analytics appear here after the first successful generation run.</p>
          )}
        </Card>

        <Card>
          <div className="card-header">
            <h3>Room Occupancy</h3>
            <span className="muted">Average room-type split</span>
          </div>
          {roomChart.length ? (
            <div className="donut-layout">
              <ResponsiveContainer width="100%" height={280}>
                <PieChart>
                  <Pie data={roomChart} dataKey="value" innerRadius={65} outerRadius={100} paddingAngle={3}>
                    {roomChart.map((segment) => (
                      <Cell key={segment.name} fill={segment.color} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
              <div className="donut-legend">
                {roomChart.map((segment) => (
                  <div key={segment.name} className="legend-row">
                    <span className="legend-dot" style={{ background: segment.color }} />
                    <span>{segment.name}</span>
                    <strong>{segment.value}%</strong>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <p className="muted">Room analytics will show up here once a timetable is generated.</p>
          )}
        </Card>
      </div>
    </div>
  );
}
