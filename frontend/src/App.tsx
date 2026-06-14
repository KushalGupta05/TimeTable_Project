import React, { Suspense } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { RequireAdmin, RequireTeacher, useAuth } from "./auth";
import { AdminLayout, TeacherLayout } from "./components/layout";

const LoginPage = React.lazy(() => import("./pages/LoginPage").then(m => ({ default: m.LoginPage })));
const DashboardPage = React.lazy(() => import("./pages/DashboardPage").then(m => ({ default: m.DashboardPage })));
const SubjectsPage = React.lazy(() => import("./pages/SubjectsPage").then(m => ({ default: m.SubjectsPage })));
const DepartmentsPage = React.lazy(() => import("./pages/DepartmentsPage").then(m => ({ default: m.DepartmentsPage })));
const FacultyPage = React.lazy(() => import("./pages/FacultyPage").then(m => ({ default: m.FacultyPage })));
const RoomsPage = React.lazy(() => import("./pages/RoomsPage").then(m => ({ default: m.RoomsPage })));
const GroupsPage = React.lazy(() => import("./pages/GroupsPage").then(m => ({ default: m.GroupsPage })));
const BacklogPage = React.lazy(() => import("./pages/BacklogPage").then(m => ({ default: m.BacklogPage })));
const GeneratePage = React.lazy(() => import("./pages/GeneratePage").then(m => ({ default: m.GeneratePage })));
const HistoryPage = React.lazy(() => import("./pages/HistoryPage").then(m => ({ default: m.HistoryPage })));
const ProgressPage = React.lazy(() => import("./pages/ProgressPage").then(m => ({ default: m.ProgressPage })));
const SessionPage = React.lazy(() => import("./pages/SessionPage").then(m => ({ default: m.SessionPage })));
const ResultsLayout = React.lazy(() => import("./pages/results/ResultsLayout").then(m => ({ default: m.ResultsLayout })));
const SectionsResultsPage = React.lazy(() => import("./pages/results/SectionsResultsPage").then(m => ({ default: m.SectionsResultsPage })));
const FacultyResultsPage = React.lazy(() => import("./pages/results/FacultyResultsPage").then(m => ({ default: m.FacultyResultsPage })));
const RoomsResultsPage = React.lazy(() => import("./pages/results/RoomsResultsPage").then(m => ({ default: m.RoomsResultsPage })));
const LabsResultsPage = React.lazy(() => import("./pages/results/LabsResultsPage").then(m => ({ default: m.LabsResultsPage })));
const BacklogResultsPage = React.lazy(() => import("./pages/results/BacklogResultsPage").then(m => ({ default: m.BacklogResultsPage })));
const TeacherDashboardPage = React.lazy(() => import("./pages/teacher/TeacherDashboardPage").then(m => ({ default: m.TeacherDashboardPage })));
const TeacherTimetablePage = React.lazy(() => import("./pages/teacher/TeacherTimetablePage").then(m => ({ default: m.TeacherTimetablePage })));
const TeacherWorkloadPage = React.lazy(() => import("./pages/teacher/TeacherWorkloadPage").then(m => ({ default: m.TeacherWorkloadPage })));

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
      <Suspense fallback={<div className="screen-loader">Loading...</div>}>
        <Routes>
          <Route path="/" element={<DefaultRedirect />} />
          <Route path="/login" element={<LoginPage />} />
          <Route element={<RequireAdmin />}>
            <Route element={<AdminLayout />}>
              <Route path="/admin/dashboard" element={<DashboardPage />} />
              <Route path="/admin/sessions" element={<SessionPage />} />
              <Route path="/admin/departments" element={<DepartmentsPage />} />
              <Route path="/admin/subjects" element={<SubjectsPage />} />
              <Route path="/admin/faculty" element={<FacultyPage />} />
              <Route path="/admin/rooms" element={<RoomsPage />} />
              <Route path="/admin/groups" element={<GroupsPage />} />
              <Route path="/admin/backlog" element={<BacklogPage />} />
              <Route path="/admin/history" element={<HistoryPage />} />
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
      </Suspense>
    </BrowserRouter>
  );
}
