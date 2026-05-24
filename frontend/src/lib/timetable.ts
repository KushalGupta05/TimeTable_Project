import type { BacklogSupportRow, TimetableEntry } from "../types";
import { DAYS, TIME_LABELS } from "./utils";

export interface GridCell {
  entries?: TimetableEntry[];
  rowSpan?: number;
  skip?: boolean;
  lunch?: boolean;
}

export function buildGrid(entries: TimetableEntry[]): GridCell[][] {
  const matrix: GridCell[][] = Array.from({ length: TIME_LABELS.length }, () =>
    Array.from({ length: DAYS.length }, () => ({}) as GridCell),
  );

  for (let slot = 0; slot < TIME_LABELS.length; slot += 1) {
    matrix[slot][0] = matrix[slot][0];
  }

  for (let day = 0; day < DAYS.length; day += 1) {
    matrix[3][day] = { lunch: true };
  }

  const sorted = [...entries].sort((a, b) => {
    if (a.day !== b.day) {
      return a.day - b.day;
    }
    return a.start_slot - b.start_slot;
  });

  for (const entry of sorted) {
    const cell = matrix[entry.start_slot][entry.day];
    if (!cell.entries) {
      matrix[entry.start_slot][entry.day] = {
        entries: [entry],
        rowSpan: entry.duration,
      };
    } else {
      cell.entries.push(entry);
    }

    for (let slot = entry.start_slot + 1; slot < entry.end_slot; slot += 1) {
      matrix[slot][entry.day] = { skip: true };
    }
  }

  return matrix;
}

export function sectionEntries(
  entries: TimetableEntry[],
  group: string,
  batchMode: "full" | "batch-1" | "batch-2" | "batch-3",
): TimetableEntry[] {
  return entries.filter((entry) => {
    if (entry.group !== group) {
      return false;
    }
    if (batchMode === "full") {
      return true;
    }
    const batchNumber = Number(batchMode.split("-")[1]);
    return entry.type === "Theory" || entry.batch_num === batchNumber;
  });
}

export function facultyEntries(entries: TimetableEntry[], faculty: string): TimetableEntry[] {
  return entries.filter((entry) => entry.faculty === faculty);
}

export function roomEntries(entries: TimetableEntry[], room: string): TimetableEntry[] {
  return entries.filter((entry) => entry.room === room);
}

export function groupsFromEntries(entries: TimetableEntry[]): string[] {
  return Array.from(new Set(entries.map((entry) => entry.group))).sort();
}

export function facultyFromEntries(entries: TimetableEntry[]): string[] {
  return Array.from(new Set(entries.map((entry) => entry.faculty))).sort();
}

export function roomHeatmap(entries: TimetableEntry[], room: string): Array<Array<TimetableEntry | null>> {
  const grid = Array.from({ length: DAYS.length }, () => Array.from({ length: TIME_LABELS.length }, () => null as TimetableEntry | null));
  for (const entry of entries) {
    if (entry.room !== room) {
      continue;
    }
    for (let slot = entry.start_slot; slot < entry.end_slot; slot += 1) {
      grid[entry.day][slot] = entry;
    }
  }
  return grid;
}

export function latestClashDetail(
  row: BacklogSupportRow,
  entries: TimetableEntry[],
): { current: TimetableEntry[]; backlog: TimetableEntry[]; clashLabel: string | null } {
  const current = entries.filter((entry) => {
    if (entry.group !== row.current_group) {
      return false;
    }
    return entry.type === "Theory" || !row.current_batch || entry.batch === row.current_batch;
  });

  const backlog = entries.filter((entry) => {
    if (entry.group !== row.target_group || entry.subject !== row.subject) {
      return false;
    }
    return entry.type === "Theory" || !row.target_batch || entry.batch === row.target_batch;
  });

  let clashLabel: string | null = null;
  for (const currentEntry of current) {
    for (const backlogEntry of backlog) {
      if (
        currentEntry.day === backlogEntry.day &&
        currentEntry.start_slot < backlogEntry.end_slot &&
        backlogEntry.start_slot < currentEntry.end_slot
      ) {
        clashLabel = `${DAYS[currentEntry.day]} ${TIME_LABELS[currentEntry.start_slot]}`;
        return { current, backlog, clashLabel };
      }
    }
  }

  return { current, backlog, clashLabel };
}
