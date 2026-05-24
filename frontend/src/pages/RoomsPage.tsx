import { useEffect, useMemo, useState } from "react";
import { useForm } from "react-hook-form";
import { useMutation, useQueryClient } from "@tanstack/react-query";

import { apiJson } from "../lib/api";
import { ExcelImportPanel } from "../components/ExcelImportPanel";
import { useDepartments, useLatestCompletedJob, useAnalytics, useRooms } from "../hooks/useData";
import type { Room } from "../types";
import { Badge, Button, Card, Drawer, Icon, PageHeader, SearchableMultiSelect } from "../components/ui";
import { summarizeError } from "../lib/utils";
import { Controller } from "react-hook-form";

interface RoomFormValues {
  name: string;
  room_type: "Theory" | "Lab" | "Both";
  capacity: number;
  building: string;
  floor: string;
  departments: string[];
}

const defaultValues: RoomFormValues = {
  name: "",
  room_type: "Theory",
  capacity: 60,
  building: "",
  floor: "",
  departments: [],
};

export function RoomsPage() {
  const queryClient = useQueryClient();
  const roomsQuery = useRooms();
  const { data: departments } = useDepartments();
  const latestCompleted = useLatestCompletedJob();
  const analyticsQuery = useAnalytics(latestCompleted.latestCompleted?.id, Boolean(latestCompleted.latestCompleted));
  const [search, setSearch] = useState("");
  const [editing, setEditing] = useState<Room | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const form = useForm<RoomFormValues>({ defaultValues });

  useEffect(() => {
    if (editing) {
      form.reset({
        name: editing.name,
        room_type: editing.room_type,
        capacity: editing.capacity,
        building: editing.building ?? "",
        floor: editing.floor ?? "",
        departments: editing.departments ?? [],
      });
    } else {
      form.reset(defaultValues);
    }
  }, [editing, form]);

  const utilizationMap = useMemo(() => {
    const map = new Map<string, number>();
    for (const row of analyticsQuery.data?.room_utilization ?? []) {
      map.set(row.room, row.utilization_percent);
    }
    return map;
  }, [analyticsQuery.data]);

  const filtered = useMemo(() => {
    return (roomsQuery.data ?? []).filter((room) => room.name.toLowerCase().includes(search.toLowerCase()));
  }, [roomsQuery.data, search]);

  const mutation = useMutation({
    mutationFn: async (values: RoomFormValues) =>
      apiJson<Room>(editing ? `/rooms/${editing.id}` : "/rooms", {
        method: editing ? "PUT" : "POST",
        body: JSON.stringify({
          ...values,
          building: values.building || null,
          floor: values.floor || null,
        }),
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["rooms"] });
      setDrawerOpen(false);
      setEditing(null);
    },
  });

  async function removeRoom(room: Room) {
    if (!window.confirm(`Delete ${room.name}?`)) {
      return;
    }
    await apiJson(`/rooms/${room.id}`, { method: "DELETE" });
    await queryClient.invalidateQueries({ queryKey: ["rooms"] });
  }

  return (
    <div className="page-stack">
      <PageHeader
        title="Rooms Management"
        description="Keep capacity and type clean for the active session, or upload the room workbook in one pass."
        actions={
          <Button icon={<Icon name="plus" />} onClick={() => { setEditing(null); setDrawerOpen(true); }}>
            Add Room
          </Button>
        }
      />

      <ExcelImportPanel
        kind="rooms"
        title="Bulk Import Rooms"
        description="Use the room template to upload theory, lab, and mixed rooms without hand-entering every record."
        invalidateKeys={["rooms", "jobs"]}
      />

      <Card>
        <div className="toolbar">
          <div className="search-field">
            <Icon name="search" />
            <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search rooms" />
          </div>
          <Badge tone="info">{filtered.length} rooms</Badge>
        </div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Room Code</th>
                <th>Type</th>
                <th>Departments</th>
                <th>Capacity</th>
                <th>Building</th>
                <th>Latest Util%</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {filtered.map((room) => (
                <tr key={room.id}>
                  <td>{room.name}</td>
                  <td><Badge tone={room.room_type === "Lab" ? "success" : room.room_type === "Both" ? "warning" : "info"}>{room.room_type}</Badge></td>
                  <td>
                    <div style={{ display: "flex", gap: "0.25rem", flexWrap: "wrap" }}>
                      {(room.departments ?? []).length > 0 ? (
                        room.departments.map((id) => (
                          <Badge key={id} tone="neutral">
                            {departments?.find((d) => d.id === id)?.code ?? id}
                          </Badge>
                        ))
                      ) : (
                        <Badge tone="neutral">GLOBAL</Badge>
                      )}
                    </div>
                  </td>
                  <td>{room.capacity}</td>
                  <td>{room.building ?? "-"}</td>
                  <td>{utilizationMap.get(room.name)?.toFixed(1) ?? "-"}</td>
                  <td className="row-actions">
                    <Button tone="ghost" icon={<Icon name="settings" />} onClick={() => { setEditing(room); setDrawerOpen(true); }}>
                      Edit
                    </Button>
                    <Button tone="ghost" icon={<Icon name="close" />} onClick={() => void removeRoom(room)}>
                      Delete
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Drawer
        open={drawerOpen}
        title={editing ? "Edit Room" : "Create Room"}
        subtitle="Room type and capacity are validated before jobs can start."
        onClose={() => { setDrawerOpen(false); setEditing(null); }}
        footer={
          <Button type="submit" form="room-form" icon={<Icon name="check" />}>
            {mutation.isPending ? "Saving..." : editing ? "Update Room" : "Create Room"}
          </Button>
        }
      >
        <form id="room-form" className="drawer-form" onSubmit={form.handleSubmit((values) => mutation.mutate(values))}>
          <div className="field">
            <label>Room Code</label>
            <input {...form.register("name", { required: true })} />
          </div>
          <div className="form-grid">
            <div className="field">
              <label>Type</label>
              <select {...form.register("room_type")}>
                {["Theory", "Lab", "Both"].map((option) => (
                  <option key={option} value={option}>{option}</option>
                ))}
              </select>
            </div>
            <div className="field">
              <label>Capacity</label>
              <input type="number" {...form.register("capacity", { valueAsNumber: true })} />
            </div>
          </div>
          <div className="form-grid">
            <div className="field">
              <label>Building</label>
              <input {...form.register("building")} />
            </div>
            <div className="field">
              <label>Floor</label>
              <input {...form.register("floor")} />
            </div>
          </div>
          <Controller
            control={form.control}
            name="departments"
            render={({ field }) => (
              <SearchableMultiSelect
                label="Authorized Departments (Shared Access)"
                options={(departments ?? []).map((d) => ({ value: d.id, label: `${d.name} (${d.code})` }))}
                value={field.value}
                onChange={field.onChange}
                placeholder="Tag departments..."
              />
            )}
          />
          {mutation.error ? <div className="form-error-banner">{summarizeError(mutation.error)}</div> : null}
        </form>
      </Drawer>
    </div>
  );
}
