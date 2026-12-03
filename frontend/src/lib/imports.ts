export type ImportKind =
  | "subjects"
  | "faculty"
  | "rooms"
  | "student_groups"
  | "backlog_students";

function headerValue(row: Record<string, unknown>, ...keys: string[]): unknown {
  const normalized = new Map(
    Object.entries(row).map(([key, value]) => [normalizeHeader(key), value]),
  );
  for (const key of keys) {
    if (normalized.has(normalizeHeader(key))) {
      return normalized.get(normalizeHeader(key));
    }
  }
  return undefined;
}

function normalizeHeader(value: string): string {
  return value.trim().toLowerCase().replace(/[^a-z0-9]+/g, "");
}

function asText(value: unknown): string {
  if (value === null || value === undefined) {
    return "";
  }
  return String(value).trim();
}

function asOptionalText(value: unknown): string | null {
  const text = asText(value);
  return text ? text : null;
}

function asNumber(value: unknown, fallback = 0): number {
  if (typeof value === "number") {
    return value;
  }
  const text = asText(value);
  if (!text) {
    return fallback;
  }
  const parsed = Number(text);
  return Number.isFinite(parsed) ? parsed : fallback;
}

function splitList(value: unknown): string[] {
  return asText(value)
    .split(/[,;\n]+/)
    .map((part) => part.trim())
    .filter(Boolean);
}

export async function parseImportWorkbook(kind: ImportKind, file: File): Promise<Record<string, unknown>[]> {
  const XLSX = await import("xlsx");
  const buffer = await file.arrayBuffer();
  const workbook = XLSX.read(buffer, { type: "array" });
  const firstSheet = workbook.SheetNames[0];
  if (!firstSheet) {
    throw new Error("The workbook does not contain any sheets.");
  }
  const sheet = workbook.Sheets[firstSheet];
  const rows = XLSX.utils.sheet_to_json<Record<string, unknown>>(sheet, { defval: "" });
  if (!rows.length) {
    throw new Error("The workbook contains no data rows.");
  }
  if (kind === "subjects") {
    return rows.map((row) => ({
      name: asText(headerValue(row, "Subject Name", "Name")),
      credits: asNumber(headerValue(row, "Theory Credits", "Credits"), 0),
      lab_credits: asNumber(headerValue(row, "Lab Credits", "Lab Credits"), 0),
      course_type: asText(headerValue(row, "Course Type")) || "Major",
      lab_batches: asOptionalText(headerValue(row, "Lab Batches")) ? asNumber(headerValue(row, "Lab Batches")) : null,
      semester: asOptionalText(headerValue(row, "Semester")),
      department_id: asOptionalText(headerValue(row, "Department", "Dept")),
    }));
  }
  if (kind === "faculty") {
    return rows.map((row) => ({
      name: asText(headerValue(row, "Name")),
      designation: asText(headerValue(row, "Designation")) || "Assistant Professor",
      email: asOptionalText(headerValue(row, "Email")),
      password: asOptionalText(headerValue(row, "Password")),
      qualified_subjects: splitList(headerValue(row, "Qualified Subjects", "Subjects")),
      departments: splitList(headerValue(row, "Department", "Departments", "Dept")),
      reserved_internship_hours: asNumber(headerValue(row, "Reserved Internship Hours"), 1),
      reserved_project_hours: asNumber(headerValue(row, "Reserved Project Hours"), 1),
      max_hours: asOptionalText(headerValue(row, "Max Hours"))
        ? asNumber(headerValue(row, "Max Hours"), 0)
        : null,
    }));
  }
  if (kind === "rooms") {
    return rows.map((row) => ({
      name: asText(headerValue(row, "Room Code", "Name")),
      room_type: asText(headerValue(row, "Type", "Room Type")) || "Theory",
      capacity: asNumber(headerValue(row, "Capacity"), 0),
      building: asOptionalText(headerValue(row, "Building")),
      floor: asOptionalText(headerValue(row, "Floor")),
      departments: splitList(headerValue(row, "Department", "Departments", "Dept")),
    }));
  }
  if (kind === "student_groups") {
    return rows.map((row) => ({
      name: asText(headerValue(row, "Group Name", "Name")),
      program: asText(headerValue(row, "Program")) || "FYUP",
      year: asOptionalText(headerValue(row, "Year")) ? asNumber(headerValue(row, "Year"), 1) : null,
      size: asNumber(headerValue(row, "Size", "Students"), 0),
      num_batches: asNumber(headerValue(row, "Num Batches", "Batches"), 3),
      subjects: splitList(headerValue(row, "Subjects", "Curriculum Subjects")),
      department_id: asOptionalText(headerValue(row, "Department", "Dept")),
    }));
  }

  const aggregated = new Map<string, Record<string, unknown>>();
  for (const row of rows) {
    const enrollment = asOptionalText(headerValue(row, "Enrollment No", "Student ID"));
    const name = asText(headerValue(row, "Name"));
    const currentGroup = asText(headerValue(row, "Current Group"));
    const currentBatch = asOptionalText(headerValue(row, "Current Batch"));
    const key = `${enrollment ?? name}|${currentGroup}|${currentBatch ?? ""}`;
    if (!aggregated.has(key)) {
      aggregated.set(key, {
        enrollment_no: enrollment,
        name,
        current_group: currentGroup,
        current_batch: currentBatch,
        backlogs: [],
      });
    }
    const item = aggregated.get(key);
    if (!item) {
      continue;
    }
    const backlogs = item.backlogs as Array<Record<string, unknown>>;
    const subject = asText(headerValue(row, "Backlog Subject", "Subject"));
    if (!subject) {
      continue;
    }
    backlogs.push({
      subject,
      target_group: asOptionalText(headerValue(row, "Target Group")),
      target_batch: asOptionalText(headerValue(row, "Target Batch")),
    });
  }
  return Array.from(aggregated.values());
}

export function templateHref(kind: ImportKind): string {
  return `/templates/${kind.replace(/_/g, "-")}-template.xlsx`;
}
