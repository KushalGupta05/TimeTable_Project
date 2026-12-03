import { useEffect, useMemo, useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { useMutation, useQueryClient } from "@tanstack/react-query";

import { apiJson } from "../lib/api";
import { ExcelImportPanel } from "../components/ExcelImportPanel";
import { useDepartments, useFaculty, useLatestCompletedJob, useAnalytics, useSubjects } from "../hooks/useData";
import type { Faculty } from "../types";
import { Badge, Button, Card, Drawer, Icon, PageHeader, SearchableMultiSelect } from "../components/ui";
import { summarizeError } from "../lib/utils";

interface FacultyFormValues {
  name: string;
  designation: string;
  email: string;
  password: string;
  qualified_subjects: string[];
  departments: string[];
  reserved_internship_hours: number;
  reserved_project_hours: number;
  max_hours: number | null;
}

const defaultValues: FacultyFormValues = {
  name: "",
  designation: "Assistant Professor",
  email: "",
  password: "",
  qualified_subjects: [],
  departments: [],
  reserved_internship_hours: 1,
  reserved_project_hours: 1,
  max_hours: null,
};

export function FacultyPage() {
  const queryClient = useQueryClient();
  const facultyQuery = useFaculty();
  const subjectsQuery = useSubjects();
  const { data: departments } = useDepartments();
  const latestCompleted = useLatestCompletedJob();
  const analyticsQuery = useAnalytics(latestCompleted.latestCompleted?.id, Boolean(latestCompleted.latestCompleted));
  const [search, setSearch] = useState("");
  const [editing, setEditing] = useState<Faculty | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [deleting, setDeleting] = useState<Faculty | null>(null);
  const form = useForm<FacultyFormValues>({ defaultValues });

  useEffect(() => {
    if (editing) {
      form.reset({
        name: editing.name,
        designation: editing.designation,
        email: editing.email ?? "",
        password: "",
        qualified_subjects: editing.qualified_subjects,
        departments: editing.departments ?? [],
        reserved_internship_hours: editing.reserved_internship_hours,
        reserved_project_hours: editing.reserved_project_hours,
        max_hours: editing.max_hours ?? null,
      });
    } else {
      form.reset(defaultValues);
    }
  }, [editing, form]);

  const utilizationMap = useMemo(() => {
    const map = new Map<string, number>();
    for (const row of analyticsQuery.data?.faculty_utilization ?? []) {
      map.set(row.faculty, row.utilization_percent);
    }
    return map;
  }, [analyticsQuery.data]);

  const filtered = useMemo(() => {
    return (facultyQuery.data ?? []).filter((member) =>
      member.name.toLowerCase().includes(search.toLowerCase()),
    );
  }, [facultyQuery.data, search]);

  const mutation = useMutation({
    mutationFn: async (values: FacultyFormValues) =>
      apiJson<Faculty>(editing ? `/faculty/${editing.id}` : "/faculty", {
        method: editing ? "PUT" : "POST",
        body: JSON.stringify({
          ...values,
          email: values.email || null,
          password: values.password || undefined,
          max_hours: values.max_hours || null,
        }),
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["faculty"] });
      await queryClient.invalidateQueries({ queryKey: ["jobs"] });
      setDrawerOpen(false);
      setEditing(null);
    },
  });

  const deleteMutation = useMutation({
    mutationFn: async (member: Faculty) =>
      apiJson(`/faculty/${member.id}`, { method: "DELETE" }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["faculty"] });
      setDeleting(null);
    }
  });

  return (
    <div className="page-stack">
      <PageHeader
        title="Faculty Management"
        description="Manage qualifications, reserve working hours, and enable teacher portal access with faculty email."
        actions={
          <Button icon={<Icon name="plus" />} onClick={() => { setEditing(null); setDrawerOpen(true); }}>
            Add Faculty
          </Button>
        }
      />

      <ExcelImportPanel
        existingCount={facultyQuery.data?.length}
        kind="faculty"
        title="Bulk Import Faculty"
        description="Upload the faculty template to sync qualifications and create teacher logins for rows that include email."
        invalidateKeys={["faculty", "jobs"]}
      />

      <Card>
        <div className="toolbar">
          <div className="search-field">
            <Icon name="search" />
            <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search faculty" />
          </div>
          <Badge tone="info">{filtered.length} records</Badge>
        </div>
        <div className="table-wrap">
          {facultyQuery.data?.length === 0 && !facultyQuery.isLoading ? (
            <div style={{ padding: '3rem', textAlign: 'center', color: '#64748b' }}>
              <Icon name="users" />
              <h3 style={{ margin: '1rem 0 0.5rem', color: '#0f172a' }}>No faculty added yet</h3>
              <p style={{ marginBottom: '1.5rem' }}>Get started by manually adding faculty or importing from Excel.</p>
              <Button icon={<Icon name="plus" />} onClick={() => { setEditing(null); setDrawerOpen(true); }}>
                Add Faculty
              </Button>
            </div>
          ) : (
            <table className="data-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Designation</th>
                  <th>Departments</th>
                  <th>Email</th>
                  <th>Qualified Subjects</th>
                  <th>Weekly Cap</th>
                  <th>Latest Util%</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {filtered.map((member) => (
                  <tr key={member.id}>
                    <td>{member.name}</td>
                    <td>{member.designation}</td>
                    <td>
                      <div style={{ display: "flex", gap: "0.25rem", flexWrap: "wrap" }}>
                        {(member.departments ?? []).length > 0 ? (
                          member.departments.map((id) => (
                            <Badge key={id} tone="neutral">
                              {departments?.find((d) => d.id === id)?.code ?? id}
                            </Badge>
                          ))
                        ) : (
                          <Badge tone="neutral">GLOBAL</Badge>
                        )}
                      </div>
                    </td>
                    <td>{member.email ?? "-"}</td>
                    <td className="table-list-cell">{member.qualified_subjects.join(", ")}</td>
                    <td>{member.max_hours ?? "-"}</td>
                    <td>{utilizationMap.get(member.name)?.toFixed(1) ?? "-"}</td>
                    <td className="row-actions">
                      <Button tone="ghost" icon={<Icon name="settings" />} onClick={() => { setEditing(member); setDrawerOpen(true); }}>
                        Edit
                      </Button>
                      <Button tone="ghost" icon={<Icon name="close" />} onClick={() => setDeleting(member)}>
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
            <h3 style={{ marginTop: 0 }}>Delete Faculty</h3>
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
        title={editing ? "Edit Faculty" : "Create Faculty"}
        subtitle="Qualifications drive solver assignments and workload visibility."
        onClose={() => { setDrawerOpen(false); setEditing(null); }}
        footer={
          <Button type="submit" form="faculty-form" icon={<Icon name="check" />}>
            {mutation.isPending ? "Saving..." : editing ? "Update Faculty" : "Create Faculty"}
          </Button>
        }
      >
        <form
          id="faculty-form"
          className="drawer-form"
          onSubmit={form.handleSubmit((values) => mutation.mutate(values))}
        >
          <div className="field">
            <label>Name</label>
            <input {...form.register("name", { required: true })} />
          </div>
          <div className="field">
            <label>Email for Teacher Login</label>
            <input type="email" {...form.register("email")} placeholder="teacher@college.edu" />
          </div>
          <div className="field">
            <label htmlFor="faculty-password">Set teacher login password</label>
            <input id="faculty-password" type="password" autoComplete="new-password" maxLength={128} {...form.register("password")} />
            <small>Enter a new password to enable or reset this teacher’s login.</small>
          </div>
          <div className="field">
            <label>Designation</label>
            <select {...form.register("designation")}>
              {["Professor", "Associate Professor", "Assistant Professor", "Guest Faculty"].map((option) => (
                <option key={option} value={option}>{option}</option>
              ))}
            </select>
          </div>
          <Controller
            control={form.control}
            name="departments"
            render={({ field }) => (
              <SearchableMultiSelect
                label="Authorized Departments (Shared Access)"
                options={(departments ?? []).map((d) => ({ value: d.id, label: `${d.name} (${d.code})` }))}
                value={field.value || []}
                onChange={field.onChange}
                placeholder="Tag departments..."
              />
            )}
          />
          <Controller
            control={form.control}
            name="qualified_subjects"
            render={({ field }) => (
              <SearchableMultiSelect
                label="Qualified Subjects"
                options={(subjectsQuery.data ?? []).map((subject) => ({ value: subject.name, label: subject.name }))}
                value={field.value || []}
                onChange={field.onChange}
              />
            )}
          />
          <div className="form-grid">
            <div className="field">
              <label>Reserved Internship Hours</label>
              <input type="number" {...form.register("reserved_internship_hours", { valueAsNumber: true })} />
            </div>
            <div className="field">
              <label>Reserved Project Hours</label>
              <input type="number" {...form.register("reserved_project_hours", { valueAsNumber: true })} />
            </div>
          </div>
          <div className="field">
            <label>Manual Max Hours (optional)</label>
            <input
              type="number"
              value={form.watch("max_hours") ?? ""}
              onChange={(event) =>
                form.setValue("max_hours", event.target.value ? Number(event.target.value) : null)
              }
            />
          </div>
          {mutation.error ? <div className="form-error-banner">{summarizeError(mutation.error)}</div> : null}
        </form>
      </Drawer>
    </div>
  );
}
