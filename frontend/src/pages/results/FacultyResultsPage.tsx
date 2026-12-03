import { useEffect, useMemo, useState } from "react";

import { TimetableGrid } from "../../components/timetable";
import { Badge, Card } from "../../components/ui";
import { facultyEntries, facultyFromEntries } from "../../lib/timetable";
import { useResultsData } from "./ResultsLayout";

export function FacultyResultsPage() {
  const { job, entries, analytics } = useResultsData();
  const facultyNames = useMemo(() => facultyFromEntries(entries), [entries]);
  const [faculty, setFaculty] = useState(facultyNames[0] ?? "");
  const visibleEntries = useMemo(() => facultyEntries(entries, faculty), [entries, faculty]);
  const workload = analytics.faculty_utilization.find((row) => row.faculty === faculty);

  useEffect(() => {
    if (!faculty && facultyNames[0]) {
      setFaculty(facultyNames[0]);
    }
  }, [faculty, facultyNames]);

  return (
    <div className="page-stack">
      <Card>
        <div className="faculty-selector-grid">
          {facultyNames.map((name) => (
            <button
              key={name}
              className={`faculty-chip-card ${faculty === name ? "faculty-chip-card-active" : ""}`}
              onClick={() => setFaculty(name)}
            >
              <strong>{name}</strong>
              <span>{analytics.faculty_utilization.find((row) => row.faculty === name)?.designation ?? "Faculty"}</span>
            </button>
          ))}
        </div>
      </Card>

      <Card>
        <div className="card-header">
          <h3>{faculty}</h3>
          {workload ? (
            <div className="summary-pill-row">
              <Badge tone="info">Theory {workload.theory_hours}h</Badge>
              <Badge tone="success">Lab {workload.lab_hours}h</Badge>
              <Badge tone="warning">Reserved {workload.reserved_hours}h</Badge>
              <Badge
                tone={
                  workload.status === "red"
                    ? "danger"
                    : workload.status === "amber"
                      ? "warning"
                      : "success"
                }
              >
                {workload.utilization_percent}% util
              </Badge>
            </div>
          ) : null}
        </div>
        <TimetableGrid calendar={job.schedule_config ?? undefined} entries={visibleEntries} subtitleForEntry={(entry) => `${entry.group} | ${entry.room}`} />
      </Card>
    </div>
  );
}
