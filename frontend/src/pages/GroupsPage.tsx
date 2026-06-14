import { useEffect, useMemo, useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { useMutation, useQueryClient } from "@tanstack/react-query";

import { apiJson } from "../lib/api";
import { ExcelImportPanel } from "../components/ExcelImportPanel";
import { useDepartments, useGroups, useSubjects } from "../hooks/useData";
import type { StudentGroup } from "../types";
import { Badge, Button, Card, Drawer, EmptyState, Icon, PageHeader, SearchableMultiSelect } from "../components/ui";
import { summarizeError } from "../lib/utils";

interface GroupFormValues {
  name: string;
  program: string;
  year: number | null;
  size: number;
  num_batches: number;
  subjects: string[];
  department_id: string;
}

const defaultValues: GroupFormValues = {
  name: "",
  program: "FYUP",
  year: null,
  size: 60,
  num_batches: 3,
  subjects: [],
  department_id: "",
};

export function GroupsPage() {
  const queryClient = useQueryClient();
  const groupsQuery = useGroups();
  const subjectsQuery = useSubjects();
  const { data: departments } = useDepartments();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [editing, setEditing] = useState<StudentGroup | null>(null);
  const [deleting, setDeleting] = useState<StudentGroup | null>(null);
  const form = useForm<GroupFormValues>({ defaultValues });

  const selectedGroup = useMemo(
    () => (groupsQuery.data ?? []).find((group) => group.id === selectedId) ?? (groupsQuery.data ?? [])[0] ?? null,
    [groupsQuery.data, selectedId],
  );

  useEffect(() => {
    if (editing) {
      form.reset({
        name: editing.name,
        program: editing.program,
        year: editing.year ?? null,
        size: editing.size,
        num_batches: editing.num_batches,
        subjects: editing.subjects,
        department_id: editing.department_id ?? "",
      });
    } else {
      form.reset(defaultValues);
    }
  }, [editing, form]);

  const mutation = useMutation({
    mutationFn: async (values: GroupFormValues) =>
      apiJson<StudentGroup>(editing ? `/student-groups/${editing.id}` : "/student-groups", {
        method: editing ? "PUT" : "POST",
        body: JSON.stringify({
          ...values,
          year: values.year || null,
          department_id: values.department_id || null,
        }),
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["groups"] });
      setDrawerOpen(false);
      setEditing(null);
    },
  });

  const deleteMutation = useMutation({
    mutationFn: async (group: StudentGroup) =>
      apiJson(`/student-groups/${group.id}`, { method: "DELETE" }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["groups"] });
      setDeleting(null);
    }
  });

  return (
    <div className="page-stack">
      <PageHeader
        title="Student Groups & Curriculum"
        description="Manage curriculum by group, or upload the full group sheet so subjects and batch counts stay consistent."
        actions={
          <Button icon={<Icon name="plus" />} onClick={() => { setEditing(null); setDrawerOpen(true); }}>
            Add Group
          </Button>
        }
      />

      <ExcelImportPanel
        kind="student_groups"
        title="Bulk Import Student Groups"
        description="Upload the group workbook once the subject catalog is ready for this session."
        invalidateKeys={["groups", "jobs"]}
      />

      <div className="split-layout">
        <Card className="group-list-panel">
          <div className="card-header">
            <h3>Student Groups</h3>
            <Badge tone="info">{groupsQuery.data?.length ?? 0} groups</Badge>
          </div>
          <div className="group-cards">
            {groupsQuery.data?.length === 0 && !groupsQuery.isLoading ? (
              <div style={{ padding: '2rem 1rem', textAlign: 'center', color: '#64748b' }}>
                <Icon name="users" />
                <h4 style={{ margin: '1rem 0 0.5rem', color: '#0f172a' }}>No groups added yet</h4>
                <p style={{ fontSize: '0.875rem', marginBottom: '1.5rem' }}>Create groups to assign curriculum.</p>
                <Button tone="secondary" icon={<Icon name="plus" />} onClick={() => { setEditing(null); setDrawerOpen(true); }}>
                  Add Group
                </Button>
              </div>
            ) : (
              (groupsQuery.data ?? []).map((group) => (
                <button
                  key={group.id}
                  className={`group-card ${selectedGroup?.id === group.id ? "group-card-active" : ""}`}
                  onClick={() => setSelectedId(group.id)}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
                    <strong>{group.name}</strong>
                    <Badge tone="neutral">
                      {departments?.find((d) => d.id === group.department_id)?.code ?? "GLOBAL"}
                    </Badge>
                  </div>
                  <span>{group.program}</span>
                  <div className="group-card-meta">
                    <Badge tone="info">{group.size} students</Badge>
                    <Badge tone="warning">{group.num_batches} batches</Badge>
                  </div>
                </button>
              ))
            )}
          </div>
        </Card>

        <Card className="group-detail-panel">
          {selectedGroup ? (
            <>
              <div className="card-header">
                <div>
                  <h3>{selectedGroup.name}</h3>
                  <p className="muted">
                    {selectedGroup.program} | {selectedGroup.size} students | {selectedGroup.num_batches} batches
                  </p>
                </div>
                <div className="action-row">
                  <Button tone="secondary" icon={<Icon name="settings" />} onClick={() => { setEditing(selectedGroup); setDrawerOpen(true); }}>
                    Edit
                  </Button>
                  <Button tone="ghost" icon={<Icon name="close" />} onClick={() => setDeleting(selectedGroup)}>
                    Delete
                  </Button>
                </div>
              </div>

              <div className="summary-pill-row">
                <Badge tone="info">{selectedGroup.subjects.length} assigned subjects</Badge>
                <Badge tone="warning">
                  {selectedGroup.subjects.reduce((sum, subjectName) => {
                    const subject = subjectsQuery.data?.find((item) => item.name === subjectName);
                    return sum + (subject?.credits ?? 0) + (subject?.lab_credits ?? 0) * selectedGroup.num_batches;
                  }, 0)} weekly session units
                </Badge>
              </div>

              <div className="subject-chip-grid">
                {selectedGroup.subjects.map((subject) => (
                  <span key={subject} className="chip chip-selected">{subject}</span>
                ))}
              </div>
            </>
          ) : (
            <EmptyState
              title="No groups defined"
              description="Create the first student group to start shaping curriculum data."
              action={
                <Button icon={<Icon name="plus" />} onClick={() => { setEditing(null); setDrawerOpen(true); }}>
                  Add Group
                </Button>
              }
            />
          )}
        </Card>
      </div>

      {/* Delete Confirmation Modal */}
      {deleting && (
        <div style={{
          position: 'fixed', top: 0, left: 0, right: 0, bottom: 0,
          backgroundColor: 'rgba(0,0,0,0.5)', zIndex: 1000,
          display: 'flex', alignItems: 'center', justifyContent: 'center'
        }}>
          <div style={{ background: 'white', padding: '24px', borderRadius: '8px', maxWidth: '400px', boxShadow: '0 4px 6px rgba(0,0,0,0.1)' }}>
            <h3 style={{ marginTop: 0 }}>Delete Group</h3>
            <p>Are you sure you want to delete <strong>{deleting.name}</strong>?</p>
            <p className="muted">This cannot be undone.</p>
            <div style={{ marginTop: '20px', display: 'flex', justifyContent: 'flex-end', gap: '10px' }}>
              <Button tone="secondary" onClick={() => setDeleting(null)}>Cancel</Button>
              <Button tone="danger" onClick={() => deleteMutation.mutate(deleting)}>Delete</Button>
            </div>
          </div>
        </div>
      )}

      <Drawer
        open={drawerOpen}
        title={editing ? "Edit Student Group" : "Create Student Group"}
        subtitle="Searchable subject assignment keeps the page interactive without relying on a heavy drag-and-drop builder."
        onClose={() => { setDrawerOpen(false); setEditing(null); }}
        footer={
          <Button type="submit" form="group-form" icon={<Icon name="check" />}>
            {mutation.isPending ? "Saving..." : editing ? "Update Group" : "Create Group"}
          </Button>
        }
      >
        <form id="group-form" className="drawer-form" onSubmit={form.handleSubmit((values) => mutation.mutate(values))}>
          <div className="field">
            <label>Group Name</label>
            <input {...form.register("name", { required: true })} />
          </div>
          <div className="field">
            <label>Owning Department</label>
            <select {...form.register("department_id")}>
              <option value="">GLOBAL (Shared)</option>
              {departments?.map((dept) => (
                <option key={dept.id} value={dept.id}>
                  {dept.name} ({dept.code})
                </option>
              ))}
            </select>
          </div>
          <div className="form-grid">
            <div className="field">
              <label>Program</label>
              <input {...form.register("program")} />
            </div>
            <div className="field">
              <label>Year</label>
              <input
                type="number"
                value={form.watch("year") ?? ""}
                onChange={(event) => form.setValue("year", event.target.value ? Number(event.target.value) : null)}
              />
            </div>
          </div>
          <div className="form-grid">
            <div className="field">
              <label>Total Students</label>
              <input type="number" {...form.register("size", { valueAsNumber: true })} />
            </div>
            <div className="field">
              <label>Number of Batches</label>
              <input type="number" {...form.register("num_batches", { valueAsNumber: true })} />
            </div>
          </div>
          <Controller
            control={form.control}
            name="subjects"
            render={({ field }) => (
              <SearchableMultiSelect
                label="Assigned Subjects"
                options={(subjectsQuery.data ?? []).map((subject) => ({ value: subject.name, label: subject.name }))}
                value={field.value}
                onChange={field.onChange}
              />
            )}
          />
          {mutation.error ? <div className="form-error-banner">{summarizeError(mutation.error)}</div> : null}
        </form>
      </Drawer>
    </div>
  );
}
