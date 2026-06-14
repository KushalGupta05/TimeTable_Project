import { useMemo } from "react";
import { useForm } from "react-hook-form";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";

import { useBacklogStudents, useFaculty, useGroups, useRooms, useSubjects } from "../hooks/useData";
import { apiJson } from "../lib/api";
import { useWorkspace } from "../workspace";
import type { AcademicSession } from "../types";
import { Badge, Button, Card, Icon, PageHeader, StatCard } from "../components/ui";
import { summarizeError } from "../lib/utils";

interface SessionFormValues {
  name: string;
  term: AcademicSession["term"];
  academic_year: string;
  is_active: boolean;
}

export function SessionPage() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const { sessions, currentSession, refreshSessions, selectSession } = useWorkspace();
  const subjectsQuery = useSubjects();
  const facultyQuery = useFaculty();
  const roomsQuery = useRooms();
  const groupsQuery = useGroups();
  const backlogQuery = useBacklogStudents();
  const form = useForm<SessionFormValues>({
    defaultValues: {
      name: "",
      term: "Even",
      academic_year: "2026",
      is_active: true,
    },
  });

  const stats = useMemo(
    () => [
      { label: "Subjects", value: subjectsQuery.data?.length ?? 0, icon: <Icon name="book" /> },
      { label: "Faculty", value: facultyQuery.data?.length ?? 0, icon: <Icon name="users" /> },
      { label: "Rooms", value: roomsQuery.data?.length ?? 0, icon: <Icon name="room" /> },
      { label: "Groups", value: groupsQuery.data?.length ?? 0, icon: <Icon name="groups" /> },
      { label: "Backlogs", value: backlogQuery.data?.length ?? 0, icon: <Icon name="backlog" /> },
    ],
    [subjectsQuery.data, facultyQuery.data, roomsQuery.data, groupsQuery.data, backlogQuery.data],
  );

  const mutation = useMutation({
    mutationFn: async (values: SessionFormValues) =>
      apiJson<AcademicSession>("/sessions", {
        method: "POST",
        body: JSON.stringify(values),
      }),
    onSuccess: async (created) => {
      await refreshSessions();
      selectSession(created.id);
      await queryClient.invalidateQueries();
      form.reset({ name: "", term: "Even", academic_year: "2026", is_active: true });
    },
  });

  async function activateSession(sessionId: string) {
    await apiJson<AcademicSession>(`/sessions/${sessionId}`, {
      method: "PUT",
      body: JSON.stringify({ is_active: true }),
    });
    await refreshSessions();
    selectSession(sessionId);
    await queryClient.invalidateQueries();
  }

  async function handleDeleteSession(sessionId: string) {
    if (
      !window.confirm(
        "Are you sure you want to delete this session? This will permanently remove all associated subjects, faculty, rooms, groups, and timetable jobs. This action cannot be undone."
      )
    ) {
      return;
    }
    await apiJson(`/sessions/${sessionId}`, {
      method: "DELETE",
    });
    await refreshSessions();
    await queryClient.invalidateQueries();
  }

  return (
    <div className="page-stack">
      <PageHeader
        title="Academic Sessions"
        description="Create a new semester workspace, make it active, and then upload clean Excel data into each area."
      />

      <div className="session-hero-grid">
        <Card className="session-hero-card">
          <div className="card-header">
            <h3>Current Working Session</h3>
            {currentSession ? <Badge tone="success">{currentSession.term}</Badge> : null}
          </div>
          {currentSession ? (
            <div className="session-focus">
              <strong>{currentSession.name}</strong>
              <p>{currentSession.academic_year} active workspace</p>
              <div className="summary-pill-row">
                <Button tone="secondary" icon={<Icon name="book" />} onClick={() => navigate("/admin/subjects")}>
                  Open Subject Imports
                </Button>
                <Button tone="ghost" icon={<Icon name="spark" />} onClick={() => navigate("/admin/generate")}>
                  Generate for This Session
                </Button>
              </div>
            </div>
          ) : (
            <p className="muted">Create your first academic session to start importing session-specific data.</p>
          )}
        </Card>

        <Card>
          <div className="card-header">
            <h3>Create New Session</h3>
          </div>
          <form className="inline-form" onSubmit={form.handleSubmit((values) => mutation.mutate(values))}>
            <div className="field">
              <label>Session name</label>
              <input {...form.register("name", { required: true })} placeholder="Even Semester 2026" />
            </div>
            <div className="form-grid">
              <div className="field">
                <label>Term</label>
                <select {...form.register("term")}>
                  {["Odd", "Even", "Summer", "Custom"].map((term) => (
                    <option key={term} value={term}>
                      {term}
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label>Academic year</label>
                <input {...form.register("academic_year", { required: true })} placeholder="2026-27" />
              </div>
            </div>
            <label className="toggle-field">
              <input type="checkbox" {...form.register("is_active")} />
              <span>Make active immediately</span>
            </label>
            {mutation.error ? <div className="form-error-banner">{summarizeError(mutation.error)}</div> : null}
            <Button type="submit" icon={<Icon name="plus" />} disabled={mutation.isPending}>
              {mutation.isPending ? "Creating..." : "Create Session"}
            </Button>
          </form>
        </Card>
      </div>

      <div className="stats-grid">
        {stats.map((stat) => (
          <StatCard key={stat.label} label={stat.label} value={stat.value} icon={stat.icon} />
        ))}
      </div>

      <Card>
        <div className="card-header">
          <h3>All Sessions</h3>
          <span className="muted">Switching the active session changes every CRUD page and generation run.</span>
        </div>
        <div className="session-list">
          {sessions.map((session) => (
            <div
              key={session.id}
              className={`session-row ${currentSession?.id === session.id ? "session-row-active" : ""}`}
            >
              <div>
                <strong>{session.name}</strong>
                <p>
                  {session.term} | {session.academic_year}
                </p>
              </div>
              <div className="summary-pill-row">
                {session.is_active ? <Badge tone="success">Active</Badge> : null}
                {!session.is_active ? (
                  <>
                    <Button tone="secondary" onClick={() => void activateSession(session.id)}>
                      Make Active
                    </Button>
                    <Button tone="danger" onClick={() => void handleDeleteSession(session.id)}>
                      Delete
                    </Button>
                  </>
                ) : null}
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
