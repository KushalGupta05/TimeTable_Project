import { useMemo } from "react";
import { Pie, PieChart, ResponsiveContainer, Tooltip, Cell } from "recharts";
import { Navigate, useNavigate } from "react-router-dom";

import { useAuth } from "../../auth";
import { ScheduleStrip, TimetableGrid } from "../../components/timetable";
import { Badge, Button, Card, EmptyState, Icon, PageHeader, StatCard } from "../../components/ui";
import { useJobs, useTimetable } from "../../hooks/useData";
import { statusTone } from "../../lib/utils";

const TEAL_SEGMENTS = ["#0f766e", "#14b8a6", "#99f6e4"];

export function TeacherDashboardPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const jobsQuery = useJobs(6, 15_000);
  const latestCompleted = (jobsQuery.data ?? []).find((job) => job.status === "DONE" || job.status === "FEASIBLE") ?? null;
  const timetableQuery = useTimetable(latestCompleted?.id, Boolean(latestCompleted));

  const entries = timetableQuery.data ?? [];
  const todayName = new Date().toLocaleDateString("en-US", { weekday: "long" });
  const todayEntries = entries.filter((entry) => entry.day_name.slice(0, 3).toLowerCase() === todayName.slice(0, 3).toLowerCase());

  const subjectBreakdown = useMemo(() => {
    const map = new Map<string, number>();
    for (const entry of entries) {
      map.set(entry.subject, (map.get(entry.subject) ?? 0) + entry.duration);
    }
    return Array.from(map.entries())
      .sort((left, right) => right[1] - left[1])
      .slice(0, 3)
      .map(([name, value], index) => ({ name, value, color: TEAL_SEGMENTS[index] ?? TEAL_SEGMENTS[2] }));
  }, [entries]);

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  return (
    <div className="page-stack">
      <PageHeader
        title={`Welcome, ${user.full_name}`}
        description="Your teaching schedule for the active academic session, with today first and the rest close behind."
        actions={
          <Button tone="secondary" icon={<Icon name="results" />} onClick={() => navigate("/teacher/timetable")}>
            Open Weekly Timetable
          </Button>
        }
      />

      <Card className="teacher-banner">
        <div>
          <span className="eyebrow">Today</span>
          <strong>{todayEntries.length ? `${todayEntries.length} scheduled blocks` : "No classes scheduled today"}</strong>
          <p>
            {todayEntries.length
              ? todayEntries.map((entry) => `${entry.time} ${entry.subject}`).join(" | ")
              : "Use the weekly timetable to review the rest of the week."}
          </p>
        </div>
        {latestCompleted ? <Badge tone={statusTone(latestCompleted.status)}>{latestCompleted.status}</Badge> : null}
      </Card>

      <div className="stats-grid">
        <StatCard label="Weekly Sessions" value={entries.length} icon={<Icon name="clock" />} />
        <StatCard
          label="Subjects This Week"
          value={new Set(entries.map((entry) => entry.subject)).size}
          icon={<Icon name="book" />}
        />
        <StatCard
          label="Rooms Used"
          value={new Set(entries.map((entry) => entry.room)).size}
          icon={<Icon name="room" />}
        />
        <StatCard
          label="Labs Assigned"
          value={entries.filter((entry) => entry.type === "Lab").length}
          icon={<Icon name="spark" />}
        />
      </div>

      <div className="grid-2">
        <Card>
          <div className="card-header">
            <h3>Today&apos;s Schedule</h3>
            <span className="muted">{todayName}</span>
          </div>
          {todayEntries.length ? (
            <div className="agenda-list">
              {todayEntries.map((entry) => (
                <div key={`${entry.session_id}-${entry.time}`} className="agenda-row">
                  <div>
                    <strong>{entry.time}</strong>
                    <p>{entry.subject}</p>
                  </div>
                  <div className="agenda-meta">
                    <Badge tone={entry.type === "Lab" ? "success" : "info"}>{entry.type}</Badge>
                    <span>{entry.group}</span>
                    <span>{entry.room}</span>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <EmptyState
              title="Free today"
              description="No teaching slots are assigned to you for the selected day."
            />
          )}
        </Card>

        <Card>
          <div className="card-header">
            <h3>Subject Mix</h3>
            <span className="muted">This session&apos;s latest timetable</span>
          </div>
          {subjectBreakdown.length ? (
            <div className="donut-layout teacher-donut-layout">
              <ResponsiveContainer width="100%" height={260}>
                <PieChart>
                  <Pie data={subjectBreakdown} dataKey="value" innerRadius={62} outerRadius={96} paddingAngle={4}>
                    {subjectBreakdown.map((segment) => (
                      <Cell key={segment.name} fill={segment.color} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
              <div className="donut-legend">
                {subjectBreakdown.map((segment) => (
                  <div key={segment.name} className="legend-row">
                    <span className="legend-dot" style={{ background: segment.color }} />
                    <span>{segment.name}</span>
                    <strong>{segment.value} hrs</strong>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <p className="muted">Your subject distribution will appear after the first timetable run for this session.</p>
          )}
        </Card>
      </div>

      <Card>
        <div className="card-header">
          <h3>Weekly Preview</h3>
          <Button tone="ghost" icon={<Icon name="results" />} onClick={() => navigate("/teacher/timetable")}>
            Full View
          </Button>
        </div>
        <ScheduleStrip calendar={latestCompleted?.schedule_config ?? undefined} label="My week" entries={entries} />
      </Card>

      <Card>
        <TimetableGrid calendar={latestCompleted?.schedule_config ?? undefined}
          title="This Week"
          entries={entries}
          subtitleForEntry={(entry) => `${entry.group} | ${entry.type}`}
        />
      </Card>
    </div>
  );
}
