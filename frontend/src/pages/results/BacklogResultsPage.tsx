import { useEffect, useMemo, useState } from "react";

import { Badge, Card } from "../../components/ui";
import { ScheduleStrip } from "../../components/timetable";
import { latestClashDetail } from "../../lib/timetable";
import { statusTone } from "../../lib/utils";
import { useResultsData } from "./ResultsLayout";

export function BacklogResultsPage() {
  const { job, entries, analytics } = useResultsData();
  const [selectedStudent, setSelectedStudent] = useState(analytics.backlog_support.students[0] ?? null);

  useEffect(() => {
    if (!selectedStudent && analytics.backlog_support.students[0]) {
      setSelectedStudent(analytics.backlog_support.students[0]);
    }
  }, [analytics.backlog_support.students, selectedStudent]);

  const detail = useMemo(
    () => (selectedStudent ? latestClashDetail(selectedStudent, entries) : null),
    [entries, selectedStudent],
  );

  return (
    <div className="page-stack">
      <Card>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Student</th>
                <th>Current Group</th>
                <th>Backlog Subject</th>
                <th>Target Group</th>
                <th>Target Batch</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {analytics.backlog_support.students.map((row) => (
                <tr key={`${row.student}-${row.subject}`} onClick={() => setSelectedStudent(row)}>
                  <td>{row.student}</td>
                  <td>{row.current_group}</td>
                  <td>{row.subject}</td>
                  <td>{row.target_group ?? "-"}</td>
                  <td>{row.target_batch ?? "-"}</td>
                  <td>
                    <Badge tone={statusTone(row.status)}>{row.status}</Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {analytics.backlog_support.warnings.length ? (
          <div className="warning-stack">
            {analytics.backlog_support.warnings.map((warning) => (
              <div key={warning} className="validation-row validation-warning">{warning}</div>
            ))}
          </div>
        ) : null}
      </Card>

      {selectedStudent && detail ? (
        <Card>
          <div className="card-header">
            <div>
              <h3>{selectedStudent.student}</h3>
              <p className="muted">{detail.clashLabel ? `Overlap accepted at ${detail.clashLabel}` : "Protected without overlap"}</p>
            </div>
            <Badge tone={detail.clashLabel ? "warning" : "success"}>
              {detail.clashLabel ? "Overlap accepted" : "Protected"}
            </Badge>
          </div>
          <div className="grid-2">
            <ScheduleStrip calendar={job.schedule_config ?? undefined} label="Current Group Sessions" entries={detail.current} />
            <ScheduleStrip calendar={job.schedule_config ?? undefined} label="Backlog Sessions" entries={detail.backlog} />
          </div>
        </Card>
      ) : null}
    </div>
  );
}
