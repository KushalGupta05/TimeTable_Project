export type Role = "SUPER_ADMIN" | "COLLEGE_ADMIN" | "FACULTY" | "STUDENT";
export type JobStatus = "PENDING" | "RUNNING" | "DONE" | "FEASIBLE" | "INFEASIBLE" | "FAILED";

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
  role: Role;
  tenant_id: string;
}

export interface User {
  id: string;
  tenant_id: string;
  email: string;
  role: Role;
  full_name: string;
  is_active: boolean;
}

export interface AcademicSession {
  id: string;
  tenant_id: string;
  name: string;
  term: "Odd" | "Even" | "Summer" | "Custom";
  academic_year: string;
  is_active: boolean;
  created_at: string;
}

export interface Department {
  id: string;
  tenant_id: string;
  name: string;
  code: string;
  created_at: string;
  updated_at: string;
  lunch_break_mode?: "fixed" | "variable";
}

export interface Subject {
  id: string;
  tenant_id: string;
  session_id: string;
  department_id?: string | null;
  name: string;
  credits: number;
  lab_credits: number;
  course_type: string;
  semester?: string | null;
  lab_batches?: number | null;
}

export interface Faculty {
  id: string;
  tenant_id: string;
  session_id: string;
  name: string;
  designation: string;
  email?: string | null;
  qualified_subjects: string[];
  departments: string[];
  reserved_internship_hours: number;
  reserved_project_hours: number;
  max_hours?: number | null;
}

export interface Room {
  id: string;
  tenant_id: string;
  session_id: string;
  name: string;
  room_type: "Theory" | "Lab" | "Both";
  capacity: number;
  building?: string | null;
  floor?: string | null;
  departments: string[];
  assigned_subjects: string[];
  assigned_groups: string[];
  is_oe_room?: boolean;
}

export interface StudentGroup {
  id: string;
  tenant_id: string;
  session_id: string;
  department_id?: string | null;
  name: string;
  program: string;
  year?: number | null;
  size: number;
  num_batches: number;
  subjects: string[];
}

export interface BacklogItem {
  subject: string;
  target_group?: string | null;
  target_batch?: string | null;
}

export interface BacklogStudent {
  id: string;
  tenant_id: string;
  session_id: string;
  enrollment_no?: string | null;
  name: string;
  current_group: string;
  current_batch?: string | null;
  backlogs: BacklogItem[];
}

export interface SolverStats {
  status: string;
  status_code: number;
  wall_time_seconds: number;
  objective_value?: number | null;
  best_objective_bound?: number | null;
  num_conflicts?: number;
  num_branches?: number;
  [key: string]: unknown;
}

export interface ScheduleConfig {
  days: string[];
  time_labels: string[];
  lunch_slot: number;
}

export interface JobOut {
  schedule_config?: ScheduleConfig | null;
  id: string;
  tenant_id: string;
  session_id: string;
  status: JobStatus;
  created_at: string;
  started_at?: string | null;
  completed_at?: string | null;
  solver_stats?: SolverStats | null;
  error_message?: string | null;
  warning_count: number;
  export_available: boolean;
  logs_excerpt?: string | null;
  target_department_id?: string | null;
}

export interface ImportSummary {
  imported: number;
  mode: "append" | "replace";
  session_id: string;
}

export interface TimetableEntry {
  session_id: number | string;
  subject: string;
  type: "Theory" | "Lab";
  course_type: string;
  group: string;
  groups?: string[];
  batch?: string | null;
  batch_num?: number | null;
  program: string;
  day: number;
  day_name: string;
  start_slot: number;
  end_slot: number;
  time: string;
  duration: number;
  workload: number;
  room_id: number;
  room: string;
  room_type: string;
  faculty_id: number;
  faculty: string;
  faculty_type: string;
}

export interface FacultyUtilizationRow {
  faculty: string;
  designation: string;
  theory_hours: number;
  lab_hours: number;
  teaching_hours: number;
  reserved_hours: number;
  total_working_hours: number;
  raw_max_hours: number;
  teaching_capacity: number;
  utilization_percent: number;
  status: "green" | "amber" | "red";
}

export interface RoomUtilizationRow {
  room: string;
  room_type: string;
  capacity: number;
  hours_used: number;
  total_available: number;
  utilization_percent: number;
}

export interface LabAssignment {
  batch: string;
  subject: string;
  faculty: string;
  room: string;
}

export interface LabRotationRow {
  group: string;
  day: string;
  time: string;
  status: string;
  rooms: string[];
  notes: string;
  assignments: LabAssignment[];
}

export interface BacklogSupportRow {
  student: string;
  current_group: string;
  current_batch?: string | null;
  subject: string;
  target_group?: string | null;
  target_batch?: string | null;
  status: string;
}

export interface Analytics {
  kpis: {
    total_sessions_scheduled: number;
    total_unscheduled: number;
    total_subjects: number;
    total_faculty: number;
    total_rooms: number;
    total_sections: number;
    solver_status?: string;
    solver_wall_time_seconds?: number;
    hard_constraints_met: string;
    student_idle_gap_slots: number;
    isolated_student_classes: number;
    backlog_warning_count: number;
  };
  faculty_utilization: FacultyUtilizationRow[];
  room_utilization: RoomUtilizationRow[];
  lab_rotation: LabRotationRow[];
  backlog_support: {
    students: BacklogSupportRow[];
    warnings: string[];
  };
}
