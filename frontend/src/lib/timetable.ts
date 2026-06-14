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

  for (let day = 0; day < DAYS.length; day += 1) {
    const dayEntries = sorted.filter((e) => e.day === day);

    let currentCluster: TimetableEntry[] = [];
    let clusterStart = -1;
    let clusterEnd = -1;

    for (const entry of dayEntries) {
      if (clusterStart === -1) {
        currentCluster = [entry];
        clusterStart = entry.start_slot;
        clusterEnd = entry.end_slot;
      } else {
        if (entry.start_slot < clusterEnd) {
          // Overlaps with current cluster
          currentCluster.push(entry);
          clusterEnd = Math.max(clusterEnd, entry.end_slot);
        } else {
          // Finalize previous cluster
          matrix[clusterStart][day] = {
            entries: currentCluster,
            rowSpan: clusterEnd - clusterStart,
          };
          for (let slot = clusterStart + 1; slot < clusterEnd; slot += 1) {
            if (slot !== 3) {
              matrix[slot][day] = { skip: true };
            }
          }

          // Start new cluster
          currentCluster = [entry];
          clusterStart = entry.start_slot;
          clusterEnd = entry.end_slot;
        }
      }
    }

    if (clusterStart !== -1) {
      matrix[clusterStart][day] = {
        entries: currentCluster,
        rowSpan: clusterEnd - clusterStart,
      };
      for (let slot = clusterStart + 1; slot < clusterEnd; slot += 1) {
        if (slot !== 3) {
          matrix[slot][day] = { skip: true };
        }
      }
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
    // Primary match: exact group name
    let groupMatches = entry.group === group;

    // Secondary match: check if this group is in the entry's `groups` array
    // This handles shared OE sessions where groups=["IT 2-A","IT 2-B","IT 2-C"]
    if (!groupMatches && entry.groups) {
      groupMatches = entry.groups.includes(group);
    }

    if (!groupMatches) {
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
  return Array.from(new Set(entries.map((entry) => entry.group)))
    .filter((g) => !g.includes("_OE"))  // Exclude synthetic OE placeholder groups
    .sort();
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
