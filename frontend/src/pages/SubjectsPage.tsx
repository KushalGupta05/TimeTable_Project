import { useEffect, useMemo, useState } from "react";
import { useForm } from "react-hook-form";
import { useMutation, useQueryClient } from "@tanstack/react-query";

import { apiJson } from "../lib/api";
import { ExcelImportPanel } from "../components/ExcelImportPanel";
import { useDepartments, useSubjects } from "../hooks/useData";
import type { Subject } from "../types";
import { Badge, Button, Card, Drawer, Icon, PageHeader } from "../components/ui";
import { summarizeError } from "../lib/utils";

interface SubjectFormValues {
  name: string;
  credits: number;
  lab_credits: number;
  course_type: string;
  semester: string;
  department_id: string;
  lab_batches?: number | null;
}

const defaultValues: SubjectFormValues = {
  name: "",
  credits: 3,
  lab_credits: 0,
  course_type: "Major",
  semester: "",
  department_id: "",
  lab_batches: null,
};

export function SubjectsPage() {
  const queryClient = useQueryClient();
  const subjectsQuery = useSubjects();
  const { data: departments } = useDepartments();
  const [search, setSearch] = useState("");
  const [editing, setEditing] = useState<Subject | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [deleting, setDeleting] = useState<Subject | null>(null);
  const form = useForm<SubjectFormValues>({ defaultValues });

  useEffect(() => {
    if (editing) {
      form.reset({
        name: editing.name,
        credits: editing.credits,
        lab_credits: editing.lab_credits,
        course_type: editing.course_type,
        semester: editing.semester ?? "",
        department_id: editing.department_id ?? "",
        lab_batches: editing.lab_batches ?? null,
      });
    } else {
      form.reset(defaultValues);
    }
  }, [editing, form]);

  const filtered = useMemo(() => {
    return (subjectsQuery.data ?? []).filter((subject) =>
      subject.name.toLowerCase().includes(search.toLowerCase()),
    );
  }, [subjectsQuery.data, search]);

  const mutation = useMutation({
    mutationFn: async (values: SubjectFormValues) => {
      return apiJson<Subject>(editing ? `/subjects/${editing.id}` : "/subjects", {
        method: editing ? "PUT" : "POST",
        body: JSON.stringify({
          ...values,
          semester: values.semester || null,
          department_id: values.department_id || null,
        }),
      });
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["subjects"] });
      setDrawerOpen(false);
      setEditing(null);
    },
  });

  const deleteMutation = useMutation({
    mutationFn: async (subject: Subject) =>
      apiJson(`/subjects/${subject.id}`, { method: "DELETE" }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["subjects"] });
      setDeleting(null);
    }
  });

  return (
    <div className="page-stack">
      <PageHeader
        title="Subject Management"
        description="Maintain the active session's subject catalog, or load many rows at once from the demo Excel template."
        actions={
          <Button icon={<Icon name="plus" />} onClick={() => { setEditing(null); setDrawerOpen(true); }}>
            Add Subject
          </Button>
        }
      />

      <ExcelImportPanel
        existingCount={subjectsQuery.data?.length}
        kind="subjects"
        title="Bulk Import Subjects"
        description="Use the template to keep names, credits, and course types consistent across the session."
        invalidateKeys={["subjects", "groups", "faculty"]}
      />

      <Card>
        <div className="toolbar">
          <div className="search-field">
            <Icon name="search" />
            <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search subjects" />
          </div>
          <Badge tone="info">{filtered.length} records</Badge>
        </div>
        <div className="table-wrap">
          {subjectsQuery.data?.length === 0 && !subjectsQuery.isLoading ? (
            <div style={{ padding: '3rem', textAlign: 'center', color: '#64748b' }}>
              <Icon name="book" />
              <h3 style={{ margin: '1rem 0 0.5rem', color: '#0f172a' }}>No subjects added yet</h3>
              <p style={{ marginBottom: '1.5rem' }}>Get started by manually adding subjects or importing from Excel.</p>
              <Button icon={<Icon name="plus" />} onClick={() => { setEditing(null); setDrawerOpen(true); }}>
                Add Subject
              </Button>
            </div>
          ) : (
            <table className="data-table">
              <thead>
                <tr>
                  <th>Subject Name</th>
                  <th>Department</th>
                  <th>Theory Credits</th>
                  <th>Lab Credits</th>
                  <th>Course Type</th>
                  <th>Semester</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {filtered.map((subject) => (
                  <tr key={subject.id}>
                    <td>{subject.name}</td>
                    <td>
                      <Badge tone="neutral">
                        {departments?.find((d) => d.id === subject.department_id)?.code ?? "GLOBAL"}
                      </Badge>
                    </td>
                    <td>{subject.credits}</td>
                    <td>{subject.lab_credits}</td>
                    <td><Badge tone="info">{subject.course_type}</Badge></td>
                    <td>{subject.semester ?? "-"}</td>
                    <td className="row-actions">
                      <Button tone="ghost" icon={<Icon name="settings" />} onClick={() => { setEditing(subject); setDrawerOpen(true); }}>
                        Edit
                      </Button>
                      <Button tone="ghost" icon={<Icon name="close" />} onClick={() => setDeleting(subject)}>
                        Delete
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </Card>

      {/* Delete Confirmation Modal */}
      {deleting && (
        <div style={{
          position: 'fixed', top: 0, left: 0, right: 0, bottom: 0,
          backgroundColor: 'rgba(0,0,0,0.5)', zIndex: 1000,
          display: 'flex', alignItems: 'center', justifyContent: 'center'
        }}>
          <div style={{ background: 'white', padding: '24px', borderRadius: '8px', maxWidth: '400px', boxShadow: '0 4px 6px rgba(0,0,0,0.1)' }}>
            <h3 style={{ marginTop: 0 }}>Delete Subject</h3>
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
        title={editing ? "Edit Subject" : "Create Subject"}
        subtitle="Validated locally, then persisted through the existing API."
        onClose={() => { setDrawerOpen(false); setEditing(null); }}
        footer={
          <Button type="submit" form="subject-form" icon={<Icon name="check" />}>
            {mutation.isPending ? "Saving..." : editing ? "Update Subject" : "Create Subject"}
          </Button>
        }
      >
        <form
          id="subject-form"
          className="drawer-form"
          onSubmit={form.handleSubmit((values) => mutation.mutate(values))}
        >
          <div className="field">
            <label>Subject Name</label>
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
              <label>Theory Credits</label>
              <input type="number" {...form.register("credits", { valueAsNumber: true, min: 0 })} />
            </div>
            <div className="field">
              <label>Lab Credits</label>
              <input type="number" {...form.register("lab_credits", { valueAsNumber: true, min: 0 })} />
            </div>
          </div>
          {(form.watch("lab_credits") || 0) > 0 && (
            <div className="field">
              <label>Lab Batches</label>
              <input type="number" min={1} max={20} placeholder="Use group batch count" {...form.register("lab_batches", { valueAsNumber: true, min: 1 })} />
            </div>
          )}
          <div className="field">
            <label>Course Type</label>
            <select {...form.register("course_type")}>
              {["Major", "Minor", "SEC", "VAC", "AEC", "Skill-Based"].map((option) => (
                <option key={option} value={option}>{option}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>Semester</label>
            <input {...form.register("semester")} placeholder="Odd 2025-26" />
          </div>
          {mutation.error ? <div className="form-error-banner">{summarizeError(mutation.error)}</div> : null}
        </form>
      </Drawer>
    </div>
  );
}
