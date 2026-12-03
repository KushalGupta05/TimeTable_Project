import { useMemo } from "react";

import { Card, Badge } from "../../components/ui";
import { RoomHeatmapCard } from "../../components/timetable";
import { useResultsData } from "./ResultsLayout";

export function RoomsResultsPage() {
  const { job, entries, analytics } = useResultsData();
  const topRooms = useMemo(
    () => analytics.room_utilization.slice().sort((left, right) => right.utilization_percent - left.utilization_percent),
    [analytics.room_utilization],
  );

  return (
    <div className="page-stack">
      <Card>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Room</th>
                <th>Type</th>
                <th>Capacity</th>
                <th>Hours Used</th>
                <th>Total Available</th>
                <th>Util%</th>
              </tr>
            </thead>
            <tbody>
              {topRooms.map((room) => (
                <tr key={room.room}>
                  <td>{room.room}</td>
                  <td>{room.room_type}</td>
                  <td>{room.capacity}</td>
                  <td>{room.hours_used}</td>
                  <td>{room.total_available}</td>
                  <td>
                    <Badge tone={room.utilization_percent > 70 ? "danger" : room.utilization_percent > 50 ? "warning" : "success"}>
                      {room.utilization_percent}%
                    </Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card>
        <div className="card-header">
          <h3>Room Heatmap</h3>
          <p className="muted">CSS-based occupancy map keeps the results viewer light.</p>
        </div>
        <div className="heatmap-card-grid">
          {topRooms.map((room) => (
            <RoomHeatmapCard calendar={job.schedule_config ?? undefined} key={room.room} room={room.room} entries={entries} />
          ))}
        </div>
      </Card>
    </div>
  );
}
