import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useEffect, useMemo, useState } from "react";

import { useAuth } from "../auth";
import { useWorkspace } from "../workspace";
import { Button, Icon, IconButton } from "./ui";
import { cls } from "../lib/utils";

const ADMIN_NAV_ITEMS = [
  { to: "/admin/dashboard", label: "Dashboard", icon: "dashboard" as const },
  { to: "/admin/sessions", label: "Sessions", icon: "calendar" as const },
  { to: "/admin/departments", label: "Departments", icon: "dashboard" as const },
  { to: "/admin/subjects", label: "Subjects", icon: "book" as const },
  { to: "/admin/faculty", label: "Faculty", icon: "users" as const },
  { to: "/admin/rooms", label: "Rooms", icon: "room" as const },
  { to: "/admin/groups", label: "Groups", icon: "groups" as const },
  { to: "/admin/backlog", label: "Backlogs", icon: "backlog" as const },
  { to: "/admin/history", label: "History", icon: "results" as const },
  { to: "/admin/generate", label: "Generate", icon: "spark" as const },
];

const TEACHER_NAV_ITEMS = [
  { to: "/teacher/dashboard", label: "Dashboard", icon: "dashboard" as const },
  { to: "/teacher/timetable", label: "My Timetable", icon: "results" as const },
  { to: "/teacher/workload", label: "My Workload", icon: "clock" as const },
];

function breadcrumbLabel(segment: string): string {
  return segment.replace(/-/g, " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function ShellLayout({
  title,
  roleLabel,
  navItems,
  theme = "admin",
}: {
  title: string;
  roleLabel: string;
  navItems: Array<{ to: string; label: string; icon: Parameters<typeof Icon>[0]["name"] }>;
  theme?: "admin" | "teacher";
}) {
  const { user, logout } = useAuth();
  const { sessions, currentSessionId, selectSession } = useWorkspace();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();

  const breadcrumbs = useMemo(() => {
    const segments = location.pathname.split("/").filter(Boolean);
    return segments.map((segment, index) => ({
      label: breadcrumbLabel(segment),
      path: `/${segments.slice(0, index + 1).join("/")}`,
    }));
  }, [location.pathname]);

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      if (e.ctrlKey && e.key === 'g') {
        e.preventDefault();
        navigate('/admin/generate');
      }
      if (e.ctrlKey && e.key === '/') {
        e.preventDefault();
        alert('Help: Use Ctrl+G to quickly navigate to the Timetable Generation page.');
      }
    }
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [navigate]);

  function handleSessionChange(sessionId: string) {
    selectSession(sessionId);
    // Job routes are session-scoped, so switching the academic session must drop any old job id
    // instead of leaving the user on a stale progress/results URL from a different term.
    if (location.pathname.startsWith("/admin/jobs/")) {
      navigate("/admin/dashboard", { replace: true });
    }
  }

  return (
    <div className={cls("app-shell", theme === "teacher" && "app-shell-teacher", mobileOpen && "app-shell-mobile-open")}>
      <button
        type="button"
        className={cls("sidebar-backdrop", mobileOpen && "sidebar-backdrop-visible")}
        onClick={() => setMobileOpen(false)}
        aria-label="Close navigation"
      />
      <aside
        className={cls(
          "sidebar",
          collapsed && "sidebar-collapsed",
          theme === "teacher" && "sidebar-teacher",
          mobileOpen && "sidebar-mobile-open",
        )}
      >
        <div className="sidebar-brand">
          <div className="brand-mark">{theme === "teacher" ? "TP" : "NT"}</div>
          {!collapsed ? (
            <div>
              <strong>{title}</strong>
              <span>{roleLabel}</span>
            </div>
          ) : null}
        </div>
        <div className="sidebar-toggle">
          <IconButton
            icon={<Icon name="menu" />}
            label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            onClick={() => setCollapsed((current) => !current)}
          />
        </div>
        <nav className="sidebar-nav">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) => cls("nav-link", isActive && "nav-link-active")}
              title={collapsed ? item.label : undefined}
            >
              <Icon name={item.icon} />
              {!collapsed ? <span>{item.label}</span> : null}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-user">
          <div className="user-avatar">{user?.full_name?.slice(0, 2).toUpperCase() ?? "US"}</div>
          {!collapsed ? (
            <div className="sidebar-user-copy">
              <strong>{user?.full_name ?? roleLabel}</strong>
              <span className="role-chip">{roleLabel}</span>
            </div>
          ) : null}
          <IconButton icon={<Icon name="logout" />} label="Logout" onClick={logout} />
        </div>
      </aside>

      <div className="main-shell">
        <header className="topbar">
          <div className="topbar-primary">
            <IconButton
              icon={<Icon name="menu" />}
              label="Open navigation"
              onClick={() => setMobileOpen(true)}
              tone="secondary"
            />
            <div className="breadcrumb-row">
              {breadcrumbs.map((crumb, index) => (
                <span key={crumb.path} className="breadcrumb-item">
                  {index > 0 ? <span className="breadcrumb-sep">/</span> : null}
                  <button type="button" onClick={() => navigate(crumb.path)}>
                    {crumb.label}
                  </button>
                </span>
              ))}
            </div>
            <div className="topbar-heading">{title}</div>
          </div>
          <div className="topbar-tools">
            <div className="search-field topbar-search">
              <Icon name="search" />
              <input placeholder="Search schedules, faculty, rooms, groups" />
            </div>
            <div className="session-switcher">
              <Icon name="calendar" />
              <select
                value={currentSessionId ?? ""}
                onChange={(event) => handleSessionChange(event.target.value)}
              >
                {sessions.map((session) => (
                  <option key={session.id} value={session.id}>
                    {session.name}
                  </option>
                ))}
              </select>
            </div>
            <IconButton icon={<Icon name="bell" />} label="Notifications" />
            <IconButton icon={<Icon name="help" />} label="Help" />
            <Button tone="ghost" icon={<Icon name="logout" />} onClick={logout}>
              Sign out
            </Button>
          </div>
        </header>
        <main className="content-shell">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

export function AdminLayout() {
  return (
    <ShellLayout
      title="NEP Timetable"
      roleLabel="College Admin"
      navItems={ADMIN_NAV_ITEMS}
      theme="admin"
    />
  );
}

export function TeacherLayout() {
  return (
    <ShellLayout
      title="Faculty Portal"
      roleLabel="Faculty"
      navItems={TEACHER_NAV_ITEMS}
      theme="teacher"
    />
  );
}
