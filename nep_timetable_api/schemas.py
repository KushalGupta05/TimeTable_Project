from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


CourseType = Literal["Major", "Minor", "SEC", "VAC", "AEC", "Skill-Based"]
Designation = Literal["Professor", "Associate Professor", "Assistant Professor", "Guest Faculty"]
RoomType = Literal["Theory", "Lab", "Both"]
Role = Literal["SUPER_ADMIN", "COLLEGE_ADMIN", "FACULTY", "STUDENT"]
JobStatus = Literal["PENDING", "RUNNING", "DONE", "FEASIBLE", "INFEASIBLE", "FAILED", "ARCHIVED"]
ImportMode = Literal["append", "replace"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TokenPair(StrictModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    role: Role
    tenant_id: str


class LoginRequest(StrictModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=255)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().lower()
        if "@" not in value:
            raise ValueError("email must contain @")
        return value


class RefreshRequest(StrictModel):
    refresh_token: str = Field(min_length=10)


class UserOut(StrictModel):
    id: str
    tenant_id: str
    email: str
    role: Role
    full_name: str
    is_active: bool


class AcademicSessionBase(StrictModel):
    name: str = Field(min_length=3, max_length=120)
    term: Literal["Odd", "Even", "Summer", "Custom"] = "Custom"
    academic_year: str = Field(min_length=2, max_length=40)
    is_active: bool = True


class AcademicSessionCreate(AcademicSessionBase):
    pass


class AcademicSessionUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=3, max_length=120)
    term: Literal["Odd", "Even", "Summer", "Custom"] | None = None
    academic_year: str | None = Field(default=None, min_length=2, max_length=40)
    is_active: bool | None = None


class AcademicSessionOut(AcademicSessionBase):
    id: str
    tenant_id: str
    status: str = "inactive"
    created_at: str
    updated_at: str


class DepartmentBase(StrictModel):
    name: str = Field(min_length=1, max_length=120)
    code: str = Field(min_length=1, max_length=20)
    lunch_break_mode: Literal["fixed", "variable"] = "fixed"


class DepartmentCreate(DepartmentBase):
    pass


class DepartmentUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    code: str | None = Field(default=None, min_length=1, max_length=20)
    lunch_break_mode: Literal["fixed", "variable"] | None = None


class DepartmentOut(DepartmentBase):
    id: str
    tenant_id: str
    created_at: str
    updated_at: str


class SubjectBase(StrictModel):
    name: str = Field(min_length=1, max_length=200)
    credits: int = Field(ge=0, le=10)
    lab_credits: int = Field(ge=0, le=10)
    course_type: CourseType = "Major"
    semester: str | None = Field(default=None, max_length=50)
    department_id: str | None = None
    lab_batches: int | None = Field(default=None, gt=0, le=20)

    @model_validator(mode="after")
    def require_any_credit(self) -> "SubjectBase":
        if self.credits == 0 and self.lab_credits == 0:
            raise ValueError("at least one theory or lab credit is required")
        return self


class SubjectCreate(SubjectBase):
    pass


class SubjectUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    credits: int | None = Field(default=None, ge=0, le=10)
    lab_credits: int | None = Field(default=None, ge=0, le=10)
    course_type: CourseType | None = None
    semester: str | None = Field(default=None, max_length=50)
    department_id: str | None = None
    lab_batches: int | None = Field(default=None, gt=0, le=20)


class SubjectOut(SubjectBase):
    id: str
    tenant_id: str
    session_id: str


class FacultyBase(StrictModel):
    name: str = Field(min_length=1, max_length=200)
    designation: Designation
    email: str | None = Field(default=None, max_length=255)
    qualified_subjects: list[str] = Field(min_length=1)
    departments: list[str] = Field(default_factory=list)
    reserved_internship_hours: int = Field(default=1, ge=0, le=40)
    reserved_project_hours: int = Field(default=1, ge=0, le=40)
    max_hours: int | None = Field(default=None, gt=0, le=60)
    max_hours_per_day: int = Field(default=4, ge=1, le=10)

    @field_validator("email")
    @classmethod
    def normalize_optional_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip().lower()
        if not value:
            return None
        if "@" not in value:
            raise ValueError("email must contain @")
        return value

    @field_validator("qualified_subjects", "departments")
    @classmethod
    def normalize_lists(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip() for value in values if value.strip()]
        return sorted(dict.fromkeys(cleaned))

    @model_validator(mode="after")
    def validate_subjects_present(self) -> "FacultyBase":
        if not self.qualified_subjects:
            raise ValueError("at least one qualified subject is required")
        return self


class FacultyCreate(FacultyBase):
    password: str | None = Field(default=None, min_length=1, max_length=128)


class FacultyUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    designation: Designation | None = None
    email: str | None = Field(default=None, max_length=255)
    password: str | None = Field(default=None, max_length=128)
    qualified_subjects: list[str] | None = None
    departments: list[str] | None = None
    reserved_internship_hours: int | None = Field(default=None, ge=0, le=40)
    reserved_project_hours: int | None = Field(default=None, ge=0, le=40)
    max_hours: int | None = Field(default=None, gt=0, le=60)
    max_hours_per_day: int | None = Field(default=None, ge=1, le=10)


class FacultyOut(FacultyBase):
    id: str
    tenant_id: str
    session_id: str


class RoomBase(StrictModel):
    name: str = Field(min_length=1, max_length=100)
    room_type: RoomType
    capacity: int = Field(gt=0, le=1000)
    building: str | None = Field(default=None, max_length=100)
    floor: str | None = Field(default=None, max_length=50)
    departments: list[str] = Field(default_factory=list)
    assigned_subjects: list[str] = Field(default_factory=list)
    assigned_groups: list[str] = Field(default_factory=list)
    is_oe_room: bool = False


class RoomCreate(RoomBase):
    pass


class RoomUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    room_type: RoomType | None = None
    capacity: int | None = Field(default=None, gt=0, le=1000)
    building: str | None = Field(default=None, max_length=100)
    floor: str | None = Field(default=None, max_length=50)
    departments: list[str] | None = None
    assigned_subjects: list[str] | None = None
    assigned_groups: list[str] | None = None
    is_oe_room: bool | None = None


class RoomOut(RoomBase):
    id: str
    tenant_id: str
    session_id: str


class StudentGroupBase(StrictModel):
    name: str = Field(min_length=1, max_length=100)
    program: str = Field(default="FYUP", min_length=1, max_length=100)
    year: int | None = Field(default=None, gt=0, le=10)
    size: int = Field(gt=0, le=1000)
    num_batches: int = Field(default=3, gt=0, le=20)
    subjects: list[str] = Field(default_factory=list)
    department_id: str | None = None

    @field_validator("subjects")
    @classmethod
    def normalize_subjects(cls, values: list[str]) -> list[str]:
        return list(dict.fromkeys(value.strip() for value in values if value.strip()))


class StudentGroupCreate(StudentGroupBase):
    pass


class StudentGroupUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    program: str | None = Field(default=None, min_length=1, max_length=100)
    year: int | None = Field(default=None, gt=0, le=10)
    size: int | None = Field(default=None, gt=0, le=1000)
    num_batches: int | None = Field(default=None, gt=0, le=20)
    subjects: list[str] | None = None
    department_id: str | None = None


class StudentGroupOut(StudentGroupBase):
    id: str
    tenant_id: str
    session_id: str


class BacklogItem(StrictModel):
    subject: str = Field(min_length=1, max_length=200)
    target_group: str | None = Field(default=None, max_length=100)
    target_batch: str | None = Field(default=None, max_length=120)


class BacklogStudentBase(StrictModel):
    enrollment_no: str | None = Field(default=None, max_length=100)
    name: str = Field(min_length=1, max_length=200)
    current_group: str = Field(min_length=1, max_length=100)
    current_batch: str | None = Field(default=None, max_length=120)
    backlogs: list[BacklogItem] = Field(min_length=1)


class BacklogStudentCreate(BacklogStudentBase):
    pass


class BacklogStudentUpdate(StrictModel):
    enrollment_no: str | None = Field(default=None, max_length=100)
    name: str | None = Field(default=None, min_length=1, max_length=200)
    current_group: str | None = Field(default=None, min_length=1, max_length=100)
    current_batch: str | None = Field(default=None, max_length=120)
    backlogs: list[BacklogItem] | None = None


class BacklogStudentOut(BacklogStudentBase):
    id: str
    tenant_id: str
    session_id: str


class ScheduleConfig(StrictModel):
    days: list[str] = Field(min_length=1)
    time_labels: list[str] = Field(min_length=2)
    slots_per_day: int = Field(ge=2)
    lunch_slot: int = Field(ge=0)
    alternative_lunch_slot: int = Field(ge=0)

    @model_validator(mode="before")
    @classmethod
    def with_defaults(cls, value):
        from nep_timetable_generator import DEFAULT_SCHEDULE_CONFIG
        if not isinstance(value, dict):
            return value
        calendar = {**DEFAULT_SCHEDULE_CONFIG, **value}
        if "alternative_lunch_slot" not in value and isinstance(calendar["slots_per_day"], int):
            calendar["alternative_lunch_slot"] = min(calendar["alternative_lunch_slot"], calendar["slots_per_day"] - 1)
        return calendar

    @model_validator(mode="after")
    def validate_grid(self):
        if len(self.time_labels) != self.slots_per_day:
            raise ValueError("Provide one time label for every slot.")
        if max(self.lunch_slot, self.alternative_lunch_slot) >= self.slots_per_day:
            raise ValueError("Lunch must be within the teaching day.")
        if any(not label.strip() for label in self.days + self.time_labels) or len(set(self.days)) != len(self.days):
            raise ValueError("Provide distinct day names and nonempty labels.")
        return self


class JobCreate(StrictModel):
    timeout_seconds: int = Field(default=900, ge=120, le=3600)
    comfort_config: dict[str, int] | None = None
    schedule_config: ScheduleConfig | None = None
    target_department_id: str | None = None


class JobOut(StrictModel):
    id: str
    tenant_id: str
    session_id: str
    status: JobStatus
    created_at: str
    started_at: str | None = None
    completed_at: str | None = None
    solver_stats: dict[str, Any] | None = None
    error_message: str | None = None
    warning_count: int = 0
    export_available: bool = False
    logs_excerpt: str | None = None
    schedule_config: dict[str, Any] | None = None
    target_department_id: str | None = None


class DeleteResponse(StrictModel):
    deleted: str


class BulkImportRequest(StrictModel):
    mode: ImportMode = "append"
    rows: list[dict[str, Any]] = Field(min_length=1)


class ImportSummary(StrictModel):
    imported: int
    mode: ImportMode
    session_id: str
