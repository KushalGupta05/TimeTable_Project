import { useMemo, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";

import { apiJson } from "../lib/api";
import { useFaculty, useGroups, useRooms, useSubjects } from "../hooks/useData";
import type { JobOut } from "../types";
import { Badge, Button, Card, Icon, PageHeader } from "../components/ui";
import { summarizeError } from "../lib/utils";

const comfortDefaults = {
  late_slot_weight: 4,
  student_gap_weight: 35,
  isolated_class_weight: 18,
  student_daily_overload_weight: 22,
  faculty_daily_overload_weight: 8,
  faculty_gap_weight: 4,
  max_student_hours_per_day: 6,
  max_faculty_hours_per_day: 5,
};

export function GeneratePage() {
  const navigate = useNavigate();
  const subjectsQuery = useSubjects();
  const facultyQuery = useFaculty();
  const roomsQuery = useRooms();
  const groupsQuery = useGroups();
  const [timeoutSeconds, setTimeoutSeconds] = useState(900);
  const [comfortConfig, setComfortConfig] = useState(comfortDefaults);

  const validations = useMemo(() => {
    const subjects = subjectsQuery.data ?? [];
    const faculty = facultyQuery.data ?? [];
    const rooms = roomsQuery.data ?? [];
    const groups = groupsQuery.data ?? [];
    const subjectNames = new Set(subjects.map((subject) => subject.name));
    const theoryRooms = rooms.filter((room) => room.room_type === "Theory" || room.room_type === "Both");
    const labRooms = rooms.filter((room) => room.room_type === "Lab" || room.room_type === "Both");
    const rows: Array<{ tone: "success" | "warning" | "danger"; message: string }> = [];

    rows.push({
      tone: faculty.length ? "success" : "danger",
      message: faculty.length
        ? `Faculty qualification coverage: ${faculty.length} faculty records available`
        : "ERROR: add faculty records before generation.",
    });

    const missingCurriculum = groups.filter((group) => group.subjects.length === 0);
    rows.push({
      tone: missingCurriculum.length ? "warning" : "success",
      message: missingCurriculum.length
        ? `${missingCurriculum.length} groups still need assigned subjects.`
        : "All student groups have assigned curriculum subjects.",
    });

    const roomErrors = groups.filter(
      (group) => !theoryRooms.some((room) => room.capacity >= group.size),
    );
    rows.push({
      tone: roomErrors.length ? "danger" : "success",
      message: roomErrors.length
        ? `ERROR: ${roomErrors[0].name} does not fit any theory-capable room.`
        : "Theory room capacity is compatible with all sections.",
    });

    const labProblems = groups.filter((group) => {
      const hasLab = group.subjects.some((subjectName) => (subjects.find((subject) => subject.name === subjectName)?.lab_credits ?? 0) > 0);
      const batchSize = Math.ceil(group.size / Math.max(group.num_batches, 1));
      return hasLab && !labRooms.some((room) => room.capacity >= batchSize);
    });
    rows.push({
      tone: labProblems.length ? "danger" : "success",
      message: labProblems.length
        ? `ERROR: no lab room can hold a ${labProblems[0].name} batch.`
        : "Lab room capacity looks ready for all practical batches.",
    });

    const uncovered = groups.flatMap((group) =>
      group.subjects.filter(
        (subjectName) =>
          subjectNames.has(subjectName) &&
          !faculty.some((member) => member.qualified_subjects.includes(subjectName)),
      ),
    );
    rows.push({
      tone: uncovered.length ? "warning" : "success",
      message: uncovered.length
        ? `Warning: some subjects may lack qualified faculty coverage (${Array.from(new Set(uncovered)).slice(0, 2).join(", ")}).`
        : "Every scheduled subject has at least one qualified faculty member.",
    });

    return rows;
  }, [facultyQuery.data, groupsQuery.data, roomsQuery.data, subjectsQuery.data]);

  const canGenerate = validations.every((row) => row.tone !== "danger");
  const estimatedMinutes = Math.max(4, Math.round(((groupsQuery.data?.length ?? 1) * (subjectsQuery.data?.length ?? 1)) / 4));

  const mutation = useMutation({
    mutationFn: async () =>
      apiJson<JobOut>("/jobs", {
        method: "POST",
        body: JSON.stringify({
          timeout_seconds: timeoutSeconds,
          comfort_config: comfortConfig,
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
            <Badge tone="info">Backend-light mode</Badge>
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
