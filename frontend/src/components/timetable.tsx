import { useState, useEffect, type ReactNode } from "react";

import type { TimetableEntry, ScheduleConfig } from "../types";
import { buildGrid, defaultCalendar, roomHeatmap } from "../lib/timetable";
import { cls } from "../lib/utils";

// Helper for subject colors
function stringToColor(str: string, isLab: boolean) {
  let hash = 0;
  for (let i = 0; i < str.length; i++) {
    hash = str.charCodeAt(i) + ((hash << 5) - hash);
  }
  const h = hash % 360;
  // Use HSL for pleasant colors. Theory gets lighter pastel, lab gets slightly more saturated/different lightness.
  return isLab ? `hsl(${h}, 60%, 85%)` : `hsl(${h}, 70%, 92%)`;
}

// Modal component for Timetable entry
function EntryModal({ entry, onClose }: { entry: TimetableEntry, onClose: () => void }) {
  useEffect(() => {
    function handleEscape(e: KeyboardEvent) {
      if (e.key === 'Escape') onClose();
    }
    window.addEventListener('keydown', handleEscape);
    return () => window.removeEventListener('keydown', handleEscape);
  }, [onClose]);

  return (
    <div style={{
      position: 'fixed', top: 0, left: 0, right: 0, bottom: 0,
      backgroundColor: 'rgba(0,0,0,0.5)', zIndex: 1000,
      display: 'flex', alignItems: 'center', justifyContent: 'center'
    }} onClick={onClose}>
      <div 
        style={{ background: 'white', padding: '24px', borderRadius: '8px', minWidth: '300px', boxShadow: '0 4px 6px rgba(0,0,0,0.1)' }}
        onClick={e => e.stopPropagation()}
      >
        <h3 style={{ marginTop: 0 }}>{entry.subject}</h3>
        <p><strong>Type:</strong> {entry.type}</p>
        <p><strong>Faculty:</strong> {entry.faculty}</p>
        <p><strong>Room:</strong> {entry.room}</p>
        <p><strong>Group:</strong> {entry.group} {entry.batch ? `(Batch ${entry.batch})` : ''}</p>
        <p><strong>Time:</strong> {entry.time} ({entry.duration} hrs)</p>
        <div style={{ marginTop: '20px', textAlign: 'right' }}>
          <button onClick={onClose} style={{ padding: '8px 16px', border: 'none', background: '#e2e8f0', borderRadius: '4px', cursor: 'pointer' }}>Close</button>
        </div>
      </div>
    </div>
  );
}

export function TimetableGrid({
  entries,
  calendar = defaultCalendar,
  title,
  subtitleForEntry,
}: {
  entries: TimetableEntry[];
  calendar?: ScheduleConfig;
  title?: string;
  subtitleForEntry: (entry: TimetableEntry) => ReactNode;
}) {
  const [hoveredSubject, setHoveredSubject] = useState<string | null>(null);
  const [selectedEntry, setSelectedEntry] = useState<TimetableEntry | null>(null);
  const grid = buildGrid(entries, calendar);

  return (
    <div className="timetable-wrap">
      {title ? <h3 className="section-title">{title}</h3> : null}
      <div className="timetable-scroll">
        <table className="timetable-table">
          <thead>
            <tr>
              <th>Time</th>
              {calendar.days.map((day) => (
                <th key={day}>{day}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {calendar.time_labels.map((label, slot) => (
              <tr key={label}>
                <th className="time-label">
                  <span>{label}</span>
                </th>
                {calendar.days.map((day, dayIndex) => {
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
                  if (!cell.entries || cell.entries.length === 0) {
                    return (
                      <td key={`${day}-${label}`} className="timetable-empty">
                        {/* Ensure gap is shown as an empty cell */}
                      </td>
                    );
                  }
                  return (
                    <td
                      key={`${day}-${label}`}
                      rowSpan={cell.rowSpan}
                      className="timetable-cell-container"
                    >
                      <div className="timetable-stack">
                        {cell.entries.map((entry, idx) => {
                          const isHovered = hoveredSubject === entry.subject;
                          const isDimmed = hoveredSubject !== null && hoveredSubject !== entry.subject;
                          const bgColor = stringToColor(entry.subject, entry.type === "Lab");
                          
                          return (
                            <div
                              key={`${entry.subject}-${idx}`}
                              onMouseEnter={() => setHoveredSubject(entry.subject)}
                              onMouseLeave={() => setHoveredSubject(null)}
                              onClick={() => setSelectedEntry(entry)}
                              className={cls(
                                "timetable-entry",
                                entry.type === "Theory" ? "timetable-theory" : "timetable-lab",
                                isHovered && "hover-highlight",
                                isDimmed && "hover-dimmed"
                              )}
                              style={{ 
                                backgroundColor: bgColor, 
                                cursor: 'pointer',
                                borderLeft: entry.type === 'Lab' ? '4px solid #475569' : 'none' 
                              }}
                            >
                              <strong style={{ fontSize: '0.9em' }}>{entry.subject}</strong>
                              <span style={{ fontSize: '0.8em', color: '#475569' }}>{subtitleForEntry(entry)}</span>
                              <small style={{ fontSize: '0.75em', display: 'block', color: '#64748b' }}>{entry.room}</small>
                            </div>
                          );
                        })}
                      </div>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {selectedEntry && (
        <EntryModal entry={selectedEntry} onClose={() => setSelectedEntry(null)} />
      )}
    </div>
  );
}

export function RoomHeatmapCard({
  room,
  entries,
  calendar = defaultCalendar,
}: {
  room: string;
  entries: TimetableEntry[];
  calendar?: ScheduleConfig;
}) {
  const heatmap = roomHeatmap(entries, room, calendar);

  return (
    <div className="heatmap-card">
      <div className="heatmap-title">{room}</div>
      <div className="heatmap-grid" style={{ gridTemplateColumns: "repeat(" + calendar.days.length + ", 1fr)" }}>
        {calendar.days.map((day) => (
          <div key={day} className="heatmap-day-label">
            {day.slice(0, 3)}
          </div>
        ))}
        {calendar.time_labels.flatMap((_, slotIndex) =>
          heatmap.map((dayEntries, dayIndex) => {
            const entry = dayEntries[slotIndex];
            return (
            <div
              key={`${room}-${dayIndex}-${slotIndex}`}
              className={cls(
                "heatmap-cell",
                entry?.type === "Theory" && "heatmap-theory",
                entry?.type === "Lab" && "heatmap-lab",
              )}
              title={entry ? `${entry.subject} | ${entry.group} | ${entry.faculty}` : "Free"}
            />
            );
          }),
        )}
      </div>
    </div>
  );
}

export function ScheduleStrip({
  label,
  entries,
  calendar = defaultCalendar,
}: {
  label: string;
  entries: TimetableEntry[];
  calendar?: ScheduleConfig;
}) {
  return (
    <div className="schedule-strip">
      <div className="schedule-strip-label">{label}</div>
      <div className="schedule-strip-days">
        {calendar.days.map((day, dayIndex) => (
          <div key={day} className="schedule-strip-day">
            <strong>{day.slice(0, 3)}</strong>
            <div className="schedule-strip-slots">
              {calendar.time_labels.map((_, slotIndex) => {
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
