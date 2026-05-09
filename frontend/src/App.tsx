import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { RequireAdmin, RequireTeacher, useAuth } from "./auth";
import { AdminLayout, TeacherLayout } from "./components/layout";
import { LoginPage } from "./pages/LoginPage";
import { DashboardPage } from "./pages/DashboardPage";
import { SubjectsPage } from "./pages/SubjectsPage";
import { FacultyPage } from "./pages/FacultyPage";
import { RoomsPage } from "./pages/RoomsPage";
import { GroupsPage } from "./pages/GroupsPage";
import { BacklogPage } from "./pages/BacklogPage";
import { GeneratePage } from "./pages/GeneratePage";
import { ProgressPage } from "./pages/ProgressPage";
import { SessionPage } from "./pages/SessionPage";
import { ResultsLayout } from "./pages/results/ResultsLayout";
import { SectionsResultsPage } from "./pages/results/SectionsResultsPage";
import { FacultyResultsPage } from "./pages/results/FacultyResultsPage";
import { RoomsResultsPage } from "./pages/results/RoomsResultsPage";
import { LabsResultsPage } from "./pages/results/LabsResultsPage";
import { BacklogResultsPage } from "./pages/results/BacklogResultsPage";
import { TeacherDashboardPage } from "./pages/teacher/TeacherDashboardPage";
import { TeacherTimetablePage } from "./pages/teacher/TeacherTimetablePage";
import { TeacherWorkloadPage } from "./pages/teacher/TeacherWorkloadPage";

function DefaultRedirect() {
  const { state, user } = useAuth();
  if (state === "loading") {
    return <div className="screen-loader">Loading workspace...</div>;
  }
  if (state !== "authed" || !user) {
    return <Navigate to="/login" replace />;
  }
  return <Navigate to={user.role === "FACULTY" ? "/teacher/dashboard" : "/admin/dashboard"} replace />;
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<DefaultRedirect />} />
        <Route path="/login" element={<LoginPage />} />
        <Route element={<RequireAdmin />}>
          <Route element={<AdminLayout />}>
            <Route path="/admin/dashboard" element={<DashboardPage />} />
            <Route path="/admin/sessions" element={<SessionPage />} />
            <Route path="/admin/subjects" element={<SubjectsPage />} />
            <Route path="/admin/faculty" element={<FacultyPage />} />
            <Route path="/admin/rooms" element={<RoomsPage />} />
            <Route path="/admin/groups" element={<GroupsPage />} />
            <Route path="/admin/backlog" element={<BacklogPage />} />
            <Route path="/admin/generate" element={<GeneratePage />} />
            <Route path="/admin/jobs/:jobId/progress" element={<ProgressPage />} />
            <Route path="/admin/jobs/:jobId/results" element={<ResultsLayout />}>
              <Route index element={<Navigate to="sections" replace />} />
              <Route path="sections" element={<SectionsResultsPage />} />
              <Route path="faculty" element={<FacultyResultsPage />} />
              <Route path="rooms" element={<RoomsResultsPage />} />
              <Route path="labs" element={<LabsResultsPage />} />
              <Route path="backlog" element={<BacklogResultsPage />} />
            </Route>
          </Route>
        </Route>
        <Route element={<RequireTeacher />}>
          <Route element={<TeacherLayout />}>
            <Route path="/teacher/dashboard" element={<TeacherDashboardPage />} />
            <Route path="/teacher/timetable" element={<TeacherTimetablePage />} />
            <Route path="/teacher/workload" element={<TeacherWorkloadPage />} />
          </Route>
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
