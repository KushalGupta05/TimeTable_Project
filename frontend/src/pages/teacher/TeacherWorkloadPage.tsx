import { useMemo } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { Badge, Card, EmptyState, PageHeader, StatCard } from "../../components/ui";
import { useJobs, useTimetable } from "../../hooks/useData";
import { statusTone } from "../../lib/utils";

export function TeacherWorkloadPage() {
  const jobsQuery = useJobs(6);
  const latestCompleted = (jobsQuery.data ?? []).find((job) => job.status === "DONE" || job.status === "FEASIBLE") ?? null;
  const timetableQuery = useTimetable(latestCompleted?.id, Boolean(latestCompleted));
  const entries = timetableQuery.data ?? [];

  const summary = useMemo(() => {
    const theoryHours = entries.filter((entry) => entry.type === "Theory").reduce((sum, entry) => sum + entry.duration, 0);
    const labHours = entries.filter((entry) => entry.type === "Lab").reduce((sum, entry) => sum + entry.duration, 0);
    const bySubject = Array.from(
      entries.reduce((map, entry) => {
        map.set(entry.subject, (map.get(entry.subject) ?? 0) + entry.duration);
        return map;
      }, new Map<string, number>()),
    ).map(([subject, hours]) => ({ subject, hours }));
    return { theoryHours, labHours, bySubject };
  }, [entries]);

  return (
    <div className="page-stack">
      <PageHeader
        title="My Workload"
        description="A straightforward breakdown of theory, labs, and subject distribution for your current session."
        actions={latestCompleted ? <Badge tone={statusTone(latestCompleted.status)}>{latestCompleted.status}</Badge> : undefined}
      />

      {!entries.length ? (
        <EmptyState
          title="No workload yet"
          description="This view becomes useful as soon as a timetable has been generated for the active session."
        />
      ) : (
        <>
          <div className="stats-grid">
            <StatCard label="Theory Hours" value={summary.theoryHours} icon={<span>T</span>} />
            <StatCard label="Lab Hours" value={summary.labHours} icon={<span>L</span>} />
            <StatCard label="Total Hours" value={summary.theoryHours + summary.labHours} icon={<span>H</span>} />
            <StatCard label="Subjects" value={summary.bySubject.length} icon={<span>S</span>} />
          </div>

          <Card>
            <div className="card-header">
              <h3>Subject Distribution</h3>
              <span className="muted">Hours assigned in the latest published timetable</span>
            </div>
            <div className="chart-wrap">
              <ResponsiveContainer width="100%" height={320}>
                <BarChart data={summary.bySubject} margin={{ top: 8, right: 24, left: 0, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#d8dde5" />
                  <XAxis dataKey="subject" stroke="#667085" />
                  <YAxis stroke="#667085" />
                  <Tooltip />
                  <Bar dataKey="hours" fill="#0f766e" radius={[8, 8, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
