import { useEffect, useMemo, useState } from "react";
import { useFieldArray, useForm } from "react-hook-form";
import { useMutation, useQueryClient } from "@tanstack/react-query";

import { apiJson } from "../lib/api";
import { ExcelImportPanel } from "../components/ExcelImportPanel";
import { useBacklogStudents, useGroups, useLatestCompletedJob, useAnalytics, useSubjects } from "../hooks/useData";
import type { BacklogStudent } from "../types";
import { Badge, Button, Card, Drawer, Icon, PageHeader } from "../components/ui";
import { backlogStatusRank, statusTone, summarizeError } from "../lib/utils";

interface BacklogRow {
  subject: string;
  target_group: string;
  target_batch: string;
}

interface BacklogFormValues {
  enrollment_no: string;
  name: string;
  current_group: string;
  current_batch: string;
  backlogs: BacklogRow[];
}

const defaultValues: BacklogFormValues = {
  enrollment_no: "",
  name: "",
  current_group: "",
  current_batch: "",
  backlogs: [{ subject: "", target_group: "", target_batch: "" }],
};

export function BacklogPage() {
  const queryClient = useQueryClient();
  const backlogQuery = useBacklogStudents();
  const groupsQuery = useGroups();
  const subjectsQuery = useSubjects();
  const latestCompleted = useLatestCompletedJob();
  const analyticsQuery = useAnalytics(latestCompleted.latestCompleted?.id, Boolean(latestCompleted.latestCompleted));
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [editing, setEditing] = useState<BacklogStudent | null>(null);
  const form = useForm<BacklogFormValues>({ defaultValues });
  const fieldArray = useFieldArray({ control: form.control, name: "backlogs" });

  useEffect(() => {
    if (editing) {
      form.reset({
        enrollment_no: editing.enrollment_no ?? "",
        name: editing.name,
        current_group: editing.current_group,
        current_batch: editing.current_batch ?? "",
        backlogs: editing.backlogs.map((item) => ({
          subject: item.subject,
          target_group: item.target_group ?? "",
          target_batch: item.target_batch ?? "",
        })),
      });
    } else {
      form.reset(defaultValues);
    }
  }, [editing, form]);

  const statusMap = useMemo(() => {
    const map = new Map<string, string>();
    for (const row of analyticsQuery.data?.backlog_support.students ?? []) {
      const current = map.get(row.student);
      if (!current || backlogStatusRank(row.status) > backlogStatusRank(current)) {
        map.set(row.student, row.status);
      }
    }
    return map;
  }, [analyticsQuery.data]);

  const mutation = useMutation({
    mutationFn: async (values: BacklogFormValues) =>
      apiJson<BacklogStudent>(editing ? `/backlog-students/${editing.id}` : "/backlog-students", {
        method: editing ? "PUT" : "POST",
        body: JSON.stringify({
          ...values,
          enrollment_no: values.enrollment_no || null,
          current_batch: values.current_batch || null,
          backlogs: values.backlogs.map((item) => ({
            ...item,
            target_group: item.target_group || null,
            target_batch: item.target_batch || null,
          })),
        }),
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["backlogStudents"] });
      await queryClient.invalidateQueries({ queryKey: ["jobs"] });
      setDrawerOpen(false);
      setEditing(null);
    },
  });

  async function removeStudent(student: BacklogStudent) {
    if (!window.confirm(`Delete ${student.name}?`)) {
      return;
    }
    await apiJson(`/backlog-students/${student.id}`, { method: "DELETE" });
    await queryClient.invalidateQueries({ queryKey: ["backlogStudents"] });
  }

  return (
    <div className="page-stack">
      <PageHeader
        title="Backlog Student Management"
        description="Register backlog support manually or upload the workbook so subject and target mappings stay clean."
        actions={
          <Button icon={<Icon name="plus" />} onClick={() => { setEditing(null); setDrawerOpen(true); }}>
            Register Backlog Student
          </Button>
        }
      />

      <ExcelImportPanel
        existingCount={backlogQuery.data?.length}
        kind="backlog_students"
        title="Bulk Import Backlog Students"
        description="The backlog template uses one row per subject to keep target-group mapping explicit and consistent."
        invalidateKeys={["backlogStudents", "jobs"]}
      />

      <Card>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Student ID</th>
                <th>Name</th>
                <th>Current Group</th>
                <th>Current Batch</th>
                <th>Backlog Subjects</th>
                <th>Target Groups</th>
                <th>Clash Status</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {(backlogQuery.data ?? []).map((student) => (
                <tr key={student.id}>
                  <td>{student.enrollment_no ?? "-"}</td>
                  <td>{student.name}</td>
                  <td>{student.current_group}</td>
                  <td>{student.current_batch ?? "-"}</td>
                  <td>{student.backlogs.map((item) => item.subject).join(", ")}</td>
                  <td>{student.backlogs.map((item) => item.target_group ?? "Auto").join(", ")}</td>
                  <td>
                    <Badge tone={statusTone(statusMap.get(student.name) ?? (analyticsQuery.data ? "Protected" : "Job Pending"))}>
                      {statusMap.get(student.name) ?? (analyticsQuery.data ? "Protected" : "Job Pending")}
                    </Badge>
                  </td>
                  <td className="row-actions">
                    <Button tone="ghost" icon={<Icon name="settings" />} onClick={() => { setEditing(student); setDrawerOpen(true); }}>
                      Edit
                    </Button>
                    <Button tone="ghost" icon={<Icon name="close" />} onClick={() => void removeStudent(student)}>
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
        title={editing ? "Edit Backlog Student" : "Register Backlog Student"}
        subtitle="Dynamic backlog rows let the admin stay fast without a heavyweight wizard."
        onClose={() => { setDrawerOpen(false); setEditing(null); }}
        footer={
          <Button type="submit" form="backlog-form" icon={<Icon name="check" />}>
            {mutation.isPending ? "Saving..." : editing ? "Update Student" : "Register Student"}
          </Button>
        }
      >
        <form id="backlog-form" className="drawer-form" onSubmit={form.handleSubmit((values) => mutation.mutate(values))}>
          <div className="field">
            <label>Enrollment No</label>
            <input {...form.register("enrollment_no")} />
          </div>
          <div className="field">
            <label>Name</label>
            <input {...form.register("name", { required: true })} />
          </div>
          <div className="form-grid">
            <div className="field">
              <label>Current Group</label>
              <select {...form.register("current_group", { required: true })}>
                <option value="">Select group</option>
                {(groupsQuery.data ?? []).map((group) => (
                  <option key={group.id} value={group.name}>{group.name}</option>
                ))}
              </select>
            </div>
            <div className="field">
              <label>Current Batch</label>
              <input {...form.register("current_batch")} placeholder="IT 3-A-B1" />
            </div>
          </div>

          <div className="stacked-section">
            <div className="card-header">
              <h3>Backlog Subjects</h3>
              <Button tone="secondary" icon={<Icon name="plus" />} onClick={() => fieldArray.append({ subject: "", target_group: "", target_batch: "" })}>
                Add Row
              </Button>
            </div>
            {fieldArray.fields.map((field, index) => (
              <div key={field.id} className="backlog-row-editor">
                <div className="field">
                  <label>Subject</label>
                  <select {...form.register(`backlogs.${index}.subject` as const, { required: true })}>
                    <option value="">Select subject</option>
                    {(subjectsQuery.data ?? []).map((subject) => (
                      <option key={subject.id} value={subject.name}>{subject.name}</option>
                    ))}
                  </select>
                </div>
                <div className="field">
                  <label>Target Group</label>
                  <select {...form.register(`backlogs.${index}.target_group` as const)}>
                    <option value="">Auto detect</option>
                    {(groupsQuery.data ?? []).map((group) => (
                      <option key={group.id} value={group.name}>{group.name}</option>
                    ))}
                  </select>
                </div>
                <div className="field">
                  <label>Target Batch</label>
                  <input {...form.register(`backlogs.${index}.target_batch` as const)} placeholder="Auto detect" />
                </div>
                <Button tone="ghost" icon={<Icon name="close" />} onClick={() => fieldArray.remove(index)}>
                  Remove
                </Button>
              </div>
            ))}
          </div>

          {mutation.error ? <div className="form-error-banner">{summarizeError(mutation.error)}</div> : null}
        </form>
      </Drawer>
    </div>
  );
}
