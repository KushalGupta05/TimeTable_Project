import { useEffect, useMemo, useState } from "react";

import { TimetableGrid } from "../../components/timetable";
import { Card, SegmentedControl } from "../../components/ui";
import { groupsFromEntries, sectionEntries } from "../../lib/timetable";
import { useResultsData } from "./ResultsLayout";

export function SectionsResultsPage() {
  const { job, entries } = useResultsData();
  const groups = useMemo(() => groupsFromEntries(entries), [entries]);
  const [group, setGroup] = useState(groups[0] ?? "");
  const [batchMode, setBatchMode] = useState("full");

  useEffect(() => {
    if (!group && groups[0]) {
      setGroup(groups[0]);
    }
  }, [group, groups]);

  const batches = [...new Set(sectionEntries(entries, group, "full").flatMap((e) => e.batch_num ? [e.batch_num] : []))].sort((a, b) => a - b);
  const visibleEntries = useMemo(() => sectionEntries(entries, group, batchMode), [batchMode, entries, group]);

  return (
    <Card>
      <div className="card-header">
        <div>
          <h3>Section Timetable</h3>
          <p className="muted">Toggle between full-section and batch-scoped views without new backend requests.</p>
        </div>
        <div className="action-row">
          <select value={group} onChange={(event) => { setGroup(event.target.value); setBatchMode("full"); }}>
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
          ...batches.map((n) => ({ label: "Batch " + n, value: "batch-" + n })),
        ]}
      />
      <TimetableGrid calendar={job.schedule_config ?? undefined}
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
