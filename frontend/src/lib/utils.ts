import type { JobStatus, TimetableEntry } from "../types";

export const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"];
export const TEACHING_SLOTS = [0, 1, 2, 4, 5, 6, 7];
export const TIME_LABELS = [
  "09:30-10:30",
  "10:30-11:30",
  "11:30-12:30",
  "12:30-13:30",
  "13:30-14:30",
  "14:30-15:30",
  "15:30-16:30",
  "16:30-17:30",
];

export function cls(...parts: Array<string | false | null | undefined>): string {
  return parts.filter(Boolean).join(" ");
}

export function formatDateTime(value?: string | null): string {
  if (!value) {
    return "-";
  }
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return value;
  }
  return parsed.toLocaleString();
}

export function formatDuration(seconds?: number): string {
  if (seconds === undefined || Number.isNaN(seconds)) {
    return "-";
  }
  if (seconds < 60) {
    return `${seconds.toFixed(1)}s`;
  }
  const minutes = Math.floor(seconds / 60);
  const remainder = Math.round(seconds % 60);
  return `${minutes}m ${remainder}s`;
}

export function statusTone(status?: string): "success" | "warning" | "danger" | "info" | "neutral" {
  if (status?.startsWith("Protected")) {
    return "success";
  }
  if (status?.startsWith("Overlap accepted")) {
    return "warning";
  }
  switch (status) {
    case "DONE":
    case "OPTIMAL":
    case "No clash":
    case "Protected":
    case "Complete rotation":
      return "success";
    case "FEASIBLE":
    case "Overlap accepted":
    case "Limited rotation":
      return "warning";
    case "FAILED":
    case "INFEASIBLE":
    case "Clash detected":
    case "Clash found":
    case "Check block":
      return "danger";
    case "RUNNING":
    case "PENDING":
      return "info";
    default:
      return "neutral";
  }
}

export function backlogStatusRank(status?: string): number {
  if (!status || status === "Job Pending") {
    return -1;
  }
  if (status.startsWith("Protected") || status === "No clash") {
    return 0;
  }
  if (status.startsWith("Overlap accepted")) {
    return 1;
  }
  return 2;
}

export function summarizeError(error: unknown): string {
  const detail = summarizeErrorDetail((error as { detail?: unknown } | null)?.detail);
  if (detail) {
    return detail;
  }
  if (error instanceof Error) {
    return error.message;
  }
  return "Something went wrong.";
}

function summarizeErrorDetail(detail: unknown): string | null {
  if (!detail) {
    return null;
  }
  if (typeof detail === "string") {
    return detail;
  }
  if (Array.isArray(detail)) {
    const parts = detail
      .map((item) => summarizeErrorDetail(item))
      .filter((item): item is string => Boolean(item));
    return parts.length ? parts.join("; ") : null;
  }
  if (typeof detail === "object") {
    if ("msg" in detail && typeof detail.msg === "string") {
      return detail.msg;
    }
    if ("detail" in detail) {
      return summarizeErrorDetail(detail.detail);
    }
    const values = Object.values(detail as Record<string, unknown>)
      .map((value) => summarizeErrorDetail(value))
      .filter((value): value is string => Boolean(value));
    return values.length ? values.join("; ") : null;
  }
  return String(detail);
}

export function isTerminal(status: JobStatus): boolean {
  return status === "DONE" || status === "FEASIBLE" || status === "FAILED" || status === "INFEASIBLE";
}

export function parseNumber(value: string, fallback = 0): number {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : fallback;
}

export function dedupe<T>(items: T[]): T[] {
  return Array.from(new Set(items));
}

export function estimateRequestedSessions(snapshot: unknown): number | null {
  const inputs = (snapshot as { inputs?: { student_groups?: Array<{ subjects?: string[] }>; subjects?: Array<{ name: string; credits: number; lab_credits: number }> } })?.inputs;
  if (!inputs?.student_groups || !inputs.subjects) {
    return null;
  }
  const subjectMap = new Map(inputs.subjects.map((subject) => [subject.name, subject]));
  let total = 0;
  for (const group of inputs.student_groups) {
    for (const subjectName of group.subjects ?? []) {
      const subject = subjectMap.get(subjectName);
      if (!subject) {
        continue;
      }
      total += Number(subject.credits ?? 0);
      total += Number(subject.lab_credits ?? 0) * 3;
    }
  }
  return total;
}

export function firstClash(entries: TimetableEntry[]): TimetableEntry | null {
  return entries.find((entry) => entry.start_slot < entry.end_slot) ?? null;
}
