import { useState } from "react";

import { Badge, Card } from "../../components/ui";
import { useResultsData } from "./ResultsLayout";
import { statusTone } from "../../lib/utils";

export function LabsResultsPage() {
  const { analytics } = useResultsData();
  const [showOnlyAttention, setShowOnlyAttention] = useState(false);

  const rows = analytics.lab_rotation.filter((row) =>
    showOnlyAttention ? row.status !== "Complete rotation" : true,
  );

  return (
    <Card>
      <div className="card-header">
        <h3>Lab Rotation Verification</h3>
        <label className="toggle-row">
          <input type="checkbox" checked={showOnlyAttention} onChange={(event) => setShowOnlyAttention(event.target.checked)} />
          <span>Show only warnings</span>
        </label>
      </div>
      <div className="table-wrap">
        <table className="data-table">
          <thead>
            <tr>
              <th>Group</th>
              <th>Day & Time</th>
              <th>Assignments</th>
              <th>Status</th>
              <th>Rooms</th>
              <th>Notes</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={`${row.group}-${row.day}-${row.time}`}>
                <td>{row.group}</td>
                <td>{row.day} {row.time}</td>
                <td className="table-list-cell">
                  {row.assignments.map((assignment) => `${assignment.batch}: ${assignment.subject}`).join(" | ")}
                </td>
                <td><Badge tone={statusTone(row.status)}>{row.status}</Badge></td>
                <td>{row.rooms.join(", ")}</td>
                <td>{row.notes || "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}
