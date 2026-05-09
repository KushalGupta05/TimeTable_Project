import type { ReactNode } from "react";

import type { TimetableEntry } from "../types";
import { buildGrid, roomHeatmap } from "../lib/timetable";
import { DAYS, TIME_LABELS, cls } from "../lib/utils";

export function TimetableGrid({
  entries,
  title,
  subtitleForEntry,
}: {
  entries: TimetableEntry[];
  title?: string;
  subtitleForEntry: (entry: TimetableEntry) => ReactNode;
}) {
  const grid = buildGrid(entries);

  return (
    <div className="timetable-wrap">
      {title ? <h3 className="section-title">{title}</h3> : null}
      <div className="timetable-scroll">
        <table className="timetable-table">
          <thead>
            <tr>
              <th>Time</th>
              {DAYS.map((day) => (
                <th key={day}>{day}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {TIME_LABELS.map((label, slot) => (
              <tr key={label}>
                <th className="time-label">
                  <span>{label}</span>
                </th>
                {DAYS.map((day, dayIndex) => {
                  const cell = grid[slot][dayIndex];
                  if (cell.skip) {
                    return null;
                  }
                  if (cell.lunch) {
                    return (
                      <td key={`${day}-${label}`} className="timetable-lunch">
                        Lunch Break
                      </td>
                    );
                  }
                  if (!cell.entry) {
                    return (
                      <td key={`${day}-${label}`} className="timetable-empty">
                        -
                      </td>
                    );
                  }
                  return (
                    <td
                      key={`${day}-${label}`}
                      rowSpan={cell.rowSpan}
                      className={cls(
                        "timetable-entry",
                        cell.entry.type === "Theory" ? "timetable-theory" : "timetable-lab",
                      )}
                    >
                      <strong>{cell.entry.subject}</strong>
                      <span>{subtitleForEntry(cell.entry)}</span>
                      <small>{cell.entry.room}</small>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function RoomHeatmapCard({
  room,
  entries,
}: {
  room: string;
  entries: TimetableEntry[];
}) {
  const heatmap = roomHeatmap(entries, room);

  return (
    <div className="heatmap-card">
      <div className="heatmap-title">{room}</div>
      <div className="heatmap-grid">
        {DAYS.map((day) => (
          <div key={day} className="heatmap-day-label">
            {day.slice(0, 3)}
          </div>
        ))}
        {heatmap.flatMap((dayEntries, dayIndex) =>
          dayEntries.map((entry, slotIndex) => (
            <div
              key={`${room}-${dayIndex}-${slotIndex}`}
              className={cls(
                "heatmap-cell",
                entry?.type === "Theory" && "heatmap-theory",
                entry?.type === "Lab" && "heatmap-lab",
              )}
              title={entry ? `${entry.subject} | ${entry.group} | ${entry.faculty}` : "Free"}
            />
          )),
        )}
      </div>
    </div>
  );
}

export function ScheduleStrip({
  label,
  entries,
}: {
  label: string;
  entries: TimetableEntry[];
}) {
  return (
    <div className="schedule-strip">
      <div className="schedule-strip-label">{label}</div>
      <div className="schedule-strip-days">
        {DAYS.map((day, dayIndex) => (
          <div key={day} className="schedule-strip-day">
            <strong>{day.slice(0, 3)}</strong>
            <div className="schedule-strip-slots">
              {TIME_LABELS.map((_, slotIndex) => {
                const hit = entries.find(
                  (entry) => entry.day === dayIndex && entry.start_slot <= slotIndex && entry.end_slot > slotIndex,
                );
                return (
                  <div
                    key={`${day}-${slotIndex}`}
                    className={cls(
                      "schedule-strip-slot",
                      hit?.type === "Theory" && "schedule-strip-theory",
                      hit?.type === "Lab" && "schedule-strip-lab",
                    )}
                    title={hit ? `${hit.subject} | ${hit.room}` : "Free"}
                  />
                );
              })}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
