import { useMemo } from "react";

import { TimetableGrid } from "../../components/timetable";
import { Badge, Card, EmptyState, PageHeader } from "../../components/ui";
import { useJobs, useTimetable } from "../../hooks/useData";
import { statusTone } from "../../lib/utils";

export function TeacherTimetablePage() {
  const jobsQuery = useJobs(6);
  const latestCompleted = (jobsQuery.data ?? []).find((job) => job.status === "DONE" || job.status === "FEASIBLE") ?? null;
  const timetableQuery = useTimetable(latestCompleted?.id, Boolean(latestCompleted));
  const entries = timetableQuery.data ?? [];

  const grouped = useMemo(() => {
    return Array.from(
      entries.reduce((map, entry) => {
        const key = entry.group;
        if (!map.has(key)) {
          map.set(key, []);
        }
        map.get(key)?.push(entry);
        return map;
      }, new Map<string, typeof entries>()),
    );
  }, [entries]);

  return (
    <div className="page-stack">
      <PageHeader
        title="My Weekly Timetable"
        description="A clean weekly view of your assigned classes in the active academic session."
        actions={latestCompleted ? <Badge tone={statusTone(latestCompleted.status)}>{latestCompleted.status}</Badge> : undefined}
      />

      {!entries.length ? (
        <EmptyState
          title="No timetable published yet"
          description="Once the admin completes a generation run for this session, your weekly schedule will appear here."
        />
      ) : (
        grouped.map(([group, groupEntries]) => (
          <Card key={group}>
            <TimetableGrid calendar={latestCompleted?.schedule_config ?? undefined}
              title={group}
              entries={groupEntries}
              subtitleForEntry={(entry) => `${entry.subject} | ${entry.room}`}
            />
          </Card>
        ))
      )}
    </div>
  );
}
