import { useEffect, useMemo, useState } from "react";
import { useForm } from "react-hook-form";
import { useMutation, useQueryClient } from "@tanstack/react-query";

import { apiJson } from "../lib/api";
import { ExcelImportPanel } from "../components/ExcelImportPanel";
import { useSubjects } from "../hooks/useData";
import type { Subject } from "../types";
import { Badge, Button, Card, Drawer, Icon, PageHeader } from "../components/ui";
import { summarizeError } from "../lib/utils";

interface SubjectFormValues {
  name: string;
  credits: number;
  lab_credits: number;
  course_type: string;
  semester: string;
}

const defaultValues: SubjectFormValues = {
  name: "",
  credits: 3,
  lab_credits: 0,
  course_type: "Major",
  semester: "",
};

export function SubjectsPage() {
  const queryClient = useQueryClient();
  const subjectsQuery = useSubjects();
  const [search, setSearch] = useState("");
  const [editing, setEditing] = useState<Subject | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const form = useForm<SubjectFormValues>({ defaultValues });

  useEffect(() => {
    if (editing) {
      form.reset({
        name: editing.name,
        credits: editing.credits,
        lab_credits: editing.lab_credits,
        course_type: editing.course_type,
        semester: editing.semester ?? "",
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
        }),
      });
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["subjects"] });
      setDrawerOpen(false);
      setEditing(null);
    },
  });

  async function removeSubject(subject: Subject) {
    if (!window.confirm(`Delete ${subject.name}?`)) {
      return;
    }
    await apiJson(`/subjects/${subject.id}`, { method: "DELETE" });
    await queryClient.invalidateQueries({ queryKey: ["subjects"] });
  }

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
          <table className="data-table">
            <thead>
              <tr>
                <th>Subject Name</th>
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
                  <td>{subject.credits}</td>
                  <td>{subject.lab_credits}</td>
                  <td><Badge tone="info">{subject.course_type}</Badge></td>
                  <td>{subject.semester ?? "-"}</td>
                  <td className="row-actions">
                    <Button tone="ghost" icon={<Icon name="settings" />} onClick={() => { setEditing(subject); setDrawerOpen(true); }}>
                      Edit
                    </Button>
                    <Button tone="ghost" icon={<Icon name="close" />} onClick={() => void removeSubject(subject)}>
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
