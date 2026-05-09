import { createContext, useContext } from "react";
import { NavLink, Outlet, useOutletContext, useParams } from "react-router-dom";

import { useAnalytics, useJob, useTimetable } from "../../hooks/useData";
import { Badge, Button, Card, Icon, PageHeader } from "../../components/ui";
import { formatDateTime, statusTone } from "../../lib/utils";
import type { Analytics, JobOut, TimetableEntry } from "../../types";
import { apiBlob } from "../../lib/api";

interface ResultsContextValue {
  jobId: string;
  job: JobOut;
  entries: TimetableEntry[];
  analytics: Analytics;
}

export function ResultsLayout() {
  const { jobId = "" } = useParams();
  const jobQuery = useJob(jobId);
  const timetableQuery = useTimetable(jobId, Boolean(jobQuery.data));
  const analyticsQuery = useAnalytics(jobId, Boolean(jobQuery.data));

  async function downloadExcel() {
    const blob = await apiBlob(`/jobs/${jobId}/export`);
    const url = window.URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `timetable-${jobId}.xlsx`;
    link.click();
    window.URL.revokeObjectURL(url);
  }

  if (!jobQuery.data || !timetableQuery.data || !analyticsQuery.data) {
    return (
      <div className="page-stack">
        <PageHeader title="Results" description="Loading the generated timetable views..." />
        <Card><p>Fetching timetable data...</p></Card>
      </div>
    );
  }

  return (
    <div className="page-stack">
      <PageHeader
        title="Timetable Results"
        description={`Job ${jobQuery.data.id.slice(0, 8)} | Generated ${formatDateTime(jobQuery.data.completed_at ?? jobQuery.data.created_at)}`}
        actions={
          <div className="action-row">
            <Badge tone={statusTone(jobQuery.data.status)}>{jobQuery.data.status}</Badge>
            <Button icon={<Icon name="download" />} onClick={() => void downloadExcel()}>
              Download Excel
            </Button>
          </div>
        }
      />

      <Card className="results-topbar-card">
        <div className="results-tabs">
          {[
            { to: "sections", label: "Section Timetable" },
            { to: "faculty", label: "Faculty Timetables" },
            { to: "rooms", label: "Room Utilization" },
            { to: "labs", label: "Lab Verification" },
            { to: "backlog", label: "Backlog Support" },
          ].map((tab) => (
            <NavLink key={tab.to} to={tab.to} className={({ isActive }) => isActive ? "results-tab results-tab-active" : "results-tab"}>
              {tab.label}
            </NavLink>
          ))}
        </div>
      </Card>

      <Outlet context={{ jobId, job: jobQuery.data, entries: timetableQuery.data, analytics: analyticsQuery.data }} />
    </div>
  );
}

export function useResultsData() {
  return useOutletContext<ResultsContextValue>();
}
