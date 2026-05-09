import { useEffect, useMemo, useState } from "react";

import { TimetableGrid } from "../../components/timetable";
import { Card, SegmentedControl } from "../../components/ui";
import { groupsFromEntries, sectionEntries } from "../../lib/timetable";
import { useResultsData } from "./ResultsLayout";

export function SectionsResultsPage() {
  const { entries } = useResultsData();
  const groups = useMemo(() => groupsFromEntries(entries), [entries]);
  const [group, setGroup] = useState(groups[0] ?? "");
  const [batchMode, setBatchMode] = useState<"full" | "batch-1" | "batch-2" | "batch-3">("full");

  useEffect(() => {
    if (!group && groups[0]) {
      setGroup(groups[0]);
    }
  }, [group, groups]);

  const visibleEntries = useMemo(() => sectionEntries(entries, group, batchMode), [batchMode, entries, group]);

  return (
    <Card>
      <div className="card-header">
        <div>
          <h3>Section Timetable</h3>
          <p className="muted">Toggle between full-section and batch-scoped views without new backend requests.</p>
        </div>
        <div className="action-row">
          <select value={group} onChange={(event) => setGroup(event.target.value)}>
            {groups.map((item) => (
              <option key={item} value={item}>{item}</option>
            ))}
          </select>
        </div>
      </div>
      <SegmentedControl
        value={batchMode}
        onChange={setBatchMode}
        options={[
          { label: "Full Section", value: "full" },
          { label: "Batch 1", value: "batch-1" },
          { label: "Batch 2", value: "batch-2" },
          { label: "Batch 3", value: "batch-3" },
        ]}
      />
      <TimetableGrid
        entries={visibleEntries}
        subtitleForEntry={(entry) => (
          <>
            {entry.type === "Lab" && entry.batch ? `${entry.batch} | ` : ""}
            {entry.faculty}
          </>
        )}
      />
    </Card>
  );
}
