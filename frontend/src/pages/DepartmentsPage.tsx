import { useState } from "react";
import { useForm } from "react-hook-form";
import { useMutation, useQueryClient } from "@tanstack/react-query";

import { apiJson } from "../lib/api";
import { useDepartments } from "../hooks/useData";
import {
  Badge,
  Button,
  Card,
  Drawer,
  EmptyState,
  Icon,
  PageHeader,
} from "../components/ui";
import { formatDateTime, summarizeError } from "../lib/utils";

interface DepartmentForm {
  name: string;
  code: string;
  lunch_break_mode: "fixed" | "variable";
}

export function DepartmentsPage() {
  const queryClient = useQueryClient();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);

  const { data: departments, isLoading } = useDepartments();

  const { register, handleSubmit, reset, setValue } = useForm<DepartmentForm>();

  const mutation = useMutation({
    mutationFn: (data: DepartmentForm) =>
      editingId
        ? apiJson(`/departments/${editingId}`, { method: "PUT", body: JSON.stringify(data) })
        : apiJson("/departments", { method: "POST", body: JSON.stringify(data) }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["departments"] });
      setDrawerOpen(false);
      setEditingId(null);
      reset();
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => apiJson(`/departments/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["departments"] });
    },
  });

  function startCreate() {
    setEditingId(null);
    reset({ name: "", code: "", lunch_break_mode: "fixed" });
    setDrawerOpen(true);
  }

  function startEdit(dept: any) {
    setEditingId(dept.id);
    setValue("name", dept.name);
    setValue("code", dept.code);
    setValue("lunch_break_mode", dept.lunch_break_mode);
    setDrawerOpen(true);
  }

  return (
    <div className="page-stack">
      <PageHeader
        title="Departments"
        description="Manage your college's departments and resource access groups."
        actions={
          <Button icon={<Icon name="plus" />} onClick={startCreate}>
            Add Department
          </Button>
        }
      />

      <Card>
        {isLoading ? (
          <div className="loading-box">Loading departments...</div>
        ) : departments?.length ? (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Department Name</th>
                  <th>Code</th>
                  <th>Lunch Mode</th>
                  <th>Created</th>
                  <th style={{ textAlign: "right" }}>Actions</th>
                </tr>
              </thead>
              <tbody>
                {departments.map((dept) => (
                  <tr key={dept.id}>
                    <td>
                      <strong>{dept.name}</strong>
                    </td>
                    <td>
                      <Badge tone="neutral">{dept.code}</Badge>
                    </td>
                    <td>
                      <Badge tone={dept.lunch_break_mode === "variable" ? "info" : "neutral"}>
                        {dept.lunch_break_mode}
                      </Badge>
                    </td>
                    <td style={{ fontSize: "0.85rem", color: "var(--color-ink-500)" }}>
                      {formatDateTime(dept.created_at)}
                    </td>
                    <td style={{ textAlign: "right" }}>
                      <div style={{ display: "inline-flex", gap: "0.5rem" }}>
                        <Button tone="ghost" onClick={() => startEdit(dept)}>
                          Edit
                        </Button>
                        <Button
                          tone="danger"
                          onClick={() => {
                            if (confirm(`Delete department ${dept.code}?`)) {
                              deleteMutation.mutate(dept.id);
                            }
                          }}
                        >
                          Delete
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            title="No departments found"
            description="Create your first department to start organizing faculty and rooms."
          />
        )}
      </Card>

      <Drawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        title={editingId ? "Edit Department" : "Add Department"}
        footer={
          <>
            <Button tone="secondary" onClick={() => setDrawerOpen(false)}>
              Cancel
            </Button>
            <Button
              tone="primary"
              disabled={mutation.isPending}
              onClick={handleSubmit((data) => mutation.mutate(data))}
            >
              {mutation.isPending ? "Saving..." : editingId ? "Save Changes" : "Create Department"}
            </Button>
          </>
        }
      >
        <form className="form-stack" onSubmit={handleSubmit((data) => mutation.mutate(data))}>
          <div className="field">
            <label>Department Name</label>
            <input
              {...register("name", { required: true })}
              placeholder="e.g. Computer Science & Engineering"
            />
          </div>
          <div className="field">
            <label>Short Code</label>
            <input
              {...register("code", { required: true })}
              placeholder="e.g. CS"
              style={{ textTransform: "uppercase" }}
            />
          </div>
          <div className="field">
            <label>Lunch Break Mode</label>
            <select {...register("lunch_break_mode")}>
              <option value="fixed">Fixed (12:30 PM - 1:30 PM)</option>
              <option value="variable">Variable (Solver Decides)</option>
            </select>
          </div>
          {mutation.error ? (
            <div className="form-error-banner">{summarizeError(mutation.error)}</div>
          ) : null}
        </form>
      </Drawer>
    </div>
  );
}
