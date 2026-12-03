import type { BacklogSupportRow, ScheduleConfig, TimetableEntry } from "../types";
import { DAYS, TIME_LABELS } from "./utils";

export const defaultCalendar: ScheduleConfig = { days: DAYS, time_labels: TIME_LABELS, lunch_slot: 3 };

export interface GridCell {
  entries?: TimetableEntry[];
  rowSpan?: number;
  skip?: boolean;
  lunch?: boolean;
}

export function buildGrid(entries: TimetableEntry[], calendar = defaultCalendar): GridCell[][] {
  const matrix: GridCell[][] = Array.from({ length: calendar.time_labels.length }, () =>
    Array.from({ length: calendar.days.length }, () => ({}) as GridCell),
  );

  for (let day = 0; day < calendar.days.length; day += 1) {
    matrix[calendar.lunch_slot][day] = { lunch: true };
  }

  const sorted = [...entries].sort((a, b) => {
    if (a.day !== b.day) {
      return a.day - b.day;
    }
    return a.start_slot - b.start_slot;
  });

  for (let day = 0; day < calendar.days.length; day += 1) {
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
            matrix[slot][day] = { skip: true };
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
        matrix[slot][day] = { skip: true };
      }
    }
  }

  return matrix;
}

export function sectionEntries(
  entries: TimetableEntry[],
  group: string,
  batchMode: string,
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
  return Array.from(new Set(entries.flatMap((entry) => entry.groups ?? [entry.group])))
    .filter((g) => !g.includes("_OE"))  // Exclude synthetic OE placeholder groups
    .sort();
}

export function facultyFromEntries(entries: TimetableEntry[]): string[] {
  return Array.from(new Set(entries.map((entry) => entry.faculty))).sort();
}

export function roomHeatmap(entries: TimetableEntry[], room: string, calendar = defaultCalendar): Array<Array<TimetableEntry | null>> {
  const grid = Array.from({ length: calendar.days.length }, () => Array.from({ length: calendar.time_labels.length }, () => null as TimetableEntry | null));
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
        clashLabel = `${currentEntry.day_name} ${currentEntry.time}`;
        return { current, backlog, clashLabel };
      }
    }
  }

  return { current, backlog, clashLabel };
}
