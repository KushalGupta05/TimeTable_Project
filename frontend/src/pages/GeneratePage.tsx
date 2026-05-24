import { useMemo, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";

import { apiJson } from "../lib/api";
import { useDepartments, useFaculty, useGroups, useRooms, useSubjects } from "../hooks/useData";
import type { JobOut } from "../types";
import { Badge, Button, Card, Icon, PageHeader } from "../components/ui";
import { summarizeError } from "../lib/utils";
import { validatePreFlight } from "../lib/validation";

const comfortDefaults = {
  late_slot_weight: 4,
  student_gap_weight: 35,
  isolated_class_weight: 18,
  student_daily_overload_weight: 22,
  faculty_daily_overload_weight: 8,
  faculty_gap_weight: 4,
  max_student_hours_per_day: 6,
  max_faculty_hours_per_day: 5,
  lab_sync_weight: 6000,
};

export function GeneratePage() {
  const navigate = useNavigate();
  const subjectsQuery = useSubjects();
  const facultyQuery = useFaculty();
  const roomsQuery = useRooms();
  const groupsQuery = useGroups();
  const { data: departments } = useDepartments();
  const [timeoutSeconds, setTimeoutSeconds] = useState(900);
  const [comfortConfig, setComfortConfig] = useState(comfortDefaults);
  const [targetDept, setTargetDept] = useState("");

  const validations = useMemo(
    () => validatePreFlight(facultyQuery.data, groupsQuery.data, roomsQuery.data, subjectsQuery.data, targetDept),
    [facultyQuery.data, groupsQuery.data, roomsQuery.data, subjectsQuery.data, targetDept]
  );

  const canGenerate = validations.every((row) => row.tone !== "danger");
  const estimatedMinutes = Math.max(4, Math.round(((groupsQuery.data?.length ?? 1) * (subjectsQuery.data?.length ?? 1)) / 4));

  const mutation = useMutation({
    mutationFn: async () =>
      apiJson<JobOut>("/jobs", {
        method: "POST",
        body: JSON.stringify({
          timeout_seconds: timeoutSeconds,
          comfort_config: comfortConfig,
          target_department_id: targetDept || null,
        }),
      }),
    onSuccess: (job) => {
      navigate(`/admin/jobs/${job.id}/progress`);
    },
  });

  return (
    <div className="page-stack">
      <PageHeader
        title="Generate Timetable"
        description="Tune only the parameters the current backend really supports: timeout and comfort weights."
        actions={
          <Button icon={<Icon name="spark" />} onClick={() => mutation.mutate()} disabled={!canGenerate || mutation.isPending}>
            {mutation.isPending ? "Launching..." : "Generate Timetable"}
          </Button>
        }
      />

      <div className="grid-2">
        <Card className="settings-card">
          <div className="card-header">
            <h3>Solver Settings</h3>
            <Badge tone={targetDept ? "warning" : "info"}>
              {targetDept ? "Department Silo Mode" : "Global Mode"}
            </Badge>
          </div>
          <div className="field">
            <label>Target Department (Generation Scope)</label>
            <select value={targetDept} onChange={(e) => setTargetDept(e.target.value)}>
              <option value="">Whole College (Global Run)</option>
              {departments?.map((dept) => (
                <option key={dept.id} value={dept.id}>
                  {dept.name} ({dept.code})
                </option>
              ))}
            </select>
            <p className="muted" style={{ fontSize: "0.75rem", marginTop: "0.5rem" }}>
              Note: FCFS resource locking applies. If you select a department, 
              previously generated slots for shared teachers/rooms will be preserved.
            </p>
          </div>
          <div className="field range-field">
            <label>Solver Timeout: {timeoutSeconds}s</label>
            <input
              type="range"
              min={120}
              max={3600}
              step={60}
              value={timeoutSeconds}
              onChange={(event) => setTimeoutSeconds(Number(event.target.value))}
            />
          </div>
          <div className="field range-field">
            <label>Student Idle Gaps: {comfortConfig.student_gap_weight}</label>
            <input
              type="range"
              min={0}
              max={100}
              value={comfortConfig.student_gap_weight}
              onChange={(event) => setComfortConfig((current) => ({ ...current, student_gap_weight: Number(event.target.value) }))}
            />
          </div>
          <div className="field range-field">
            <label>Isolated Class Penalty: {comfortConfig.isolated_class_weight}</label>
            <input
              type="range"
              min={0}
              max={100}
              value={comfortConfig.isolated_class_weight}
              onChange={(event) => setComfortConfig((current) => ({ ...current, isolated_class_weight: Number(event.target.value) }))}
            />
          </div>
          <div className="field range-field">
            <label>Student Daily Overload: {comfortConfig.student_daily_overload_weight}</label>
            <input
              type="range"
              min={0}
              max={100}
              value={comfortConfig.student_daily_overload_weight}
              onChange={(event) => setComfortConfig((current) => ({ ...current, student_daily_overload_weight: Number(event.target.value) }))}
            />
          </div>
          <div className="field range-field">
            <label>Faculty Daily Overload: {comfortConfig.faculty_daily_overload_weight}</label>
            <input
              type="range"
              min={0}
              max={100}
              value={comfortConfig.faculty_daily_overload_weight}
              onChange={(event) => setComfortConfig((current) => ({ ...current, faculty_daily_overload_weight: Number(event.target.value) }))}
            />
          </div>
          <div className="field range-field">
            <label>Late Slot Usage: {comfortConfig.late_slot_weight}</label>
            <input
              type="range"
              min={0}
              max={100}
              value={comfortConfig.late_slot_weight}
              onChange={(event) => setComfortConfig((current) => ({ ...current, late_slot_weight: Number(event.target.value) }))}
            />
          </div>
          <div className="field range-field">
            <label>Faculty Gap Weight: {comfortConfig.faculty_gap_weight}</label>
            <input
              type="range"
              min={0}
              max={100}
              value={comfortConfig.faculty_gap_weight}
              onChange={(event) => setComfortConfig((current) => ({ ...current, faculty_gap_weight: Number(event.target.value) }))}
            />
          </div>
          <div className="field range-field">
            <label>Lab Sync Priority (Latin Square): {comfortConfig.lab_sync_weight}</label>
            <input
              type="range"
              min={1000}
              max={10000}
              step={500}
              value={comfortConfig.lab_sync_weight}
              onChange={(event) => setComfortConfig((current) => ({ ...current, lab_sync_weight: Number(event.target.value) }))}
            />
          </div>
        </Card>

        <Card className="validation-card-shell">
          <div className="card-header">
            <h3>Pre-flight Validation</h3>
            <Badge tone={canGenerate ? "success" : "danger"}>{canGenerate ? "Ready" : "Blocked"}</Badge>
          </div>
          <div className="validation-list">
            {validations.map((row) => (
              <div key={row.message} className={`validation-row validation-${row.tone}`}>
                <Icon name={row.tone === "danger" ? "warning" : row.tone === "warning" ? "clock" : "check"} />
                <span>{row.message}</span>
              </div>
            ))}
          </div>
          <div className="info-panel">
            Estimated solve time: about {estimatedMinutes} minutes based on current dataset size.
          </div>
          {mutation.error ? <div className="form-error-banner">{summarizeError(mutation.error)}</div> : null}
        </Card>
      </div>
    </div>
  );
}
