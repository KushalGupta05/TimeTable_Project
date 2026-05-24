import fs from "node:fs/promises";
import path from "node:path";
import xlsx from "xlsx";

const root = path.resolve(process.cwd(), "public", "templates");
await fs.mkdir(root, { recursive: true });

const templates = [
  {
    filename: "subjects-template.xlsx",
    sheetName: "Subjects",
    rows: [
      ["Subject Name", "Theory Credits", "Lab Credits", "Course Type", "Semester", "Department"],
      ["OPERATING SYSTEM", 3, 0, "Major", "Odd Semester 2025-26", "IT"],
      ["DATABASE MANAGEMENT SYSTEM", 3, 1, "Major", "Odd Semester 2025-26", "IT"],
    ],
  },
  {
    filename: "faculty-template.xlsx",
    sheetName: "Faculty",
    rows: [
      [
        "Name",
        "Designation",
        "Email",
        "Password",
        "Qualified Subjects",
        "Department",
        "Reserved Internship Hours",
        "Reserved Project Hours",
        "Max Hours",
      ],
      [
        "Dr. Sampada Wazalwar",
        "Assistant Professor",
        "teacher@demo.local",
        "demopassword",
        "OPERATING SYSTEM, DATABASE MANAGEMENT SYSTEM",
        "IT",
        1,
        1,
        18,
      ],
    ],
  },
  {
    filename: "rooms-template.xlsx",
    sheetName: "Rooms",
    rows: [
      ["Room Code", "Type", "Capacity", "Building", "Floor", "Department"],
      ["F10", "Theory", 72, "Academic Block", "1", "IT, CS"],
      ["LAB-A", "Lab", 28, "Academic Block", "2", "IT"],
    ],
  },
  {
    filename: "student-groups-template.xlsx",
    sheetName: "StudentGroups",
    rows: [
      ["Group Name", "Program", "Year", "Size", "Num Batches", "Subjects", "Department"],
      [
        "IT 2-A",
        "FYUP",
        2,
        72,
        3,
        "OPERATING SYSTEM, DATABASE MANAGEMENT SYSTEM",
        "IT",
      ],
    ],
  },
  {
    filename: "backlog-students-template.xlsx",
    sheetName: "BacklogStudents",
    rows: [
      [
        "Enrollment No",
        "Name",
        "Current Group",
        "Current Batch",
        "Backlog Subject",
        "Target Group",
        "Target Batch",
      ],
      ["BT2026-014", "Aditi Sharma", "IT 3-A", "IT 3-A-B1", "OPERATING SYSTEM", "IT 2-A", "IT 2-A-B1"],
      ["BT2026-014", "Aditi Sharma", "IT 3-A", "IT 3-A-B1", "DATABASE MANAGEMENT SYSTEM", "IT 2-A", "IT 2-A-B2"],
    ],
  },
];

for (const template of templates) {
  const workbook = xlsx.utils.book_new();
  const sheet = xlsx.utils.aoa_to_sheet(template.rows);
  sheet["!cols"] = template.rows[0].map((header, index) => ({
    wch: Math.max(String(header).length + 4, String(template.rows[1]?.[index] ?? "").length + 4),
  }));
  xlsx.utils.book_append_sheet(workbook, sheet, template.sheetName);

  const instructionSheet = xlsx.utils.aoa_to_sheet([
    ["Instructions"],
    ["Keep the header row unchanged."],
    ["Use one workbook per data area and upload it inside the matching admin page."],
    ["For backlog students, keep one row per backlog subject."],
    ["Emails in the faculty sheet create teacher logins with the default teacher password."],
  ]);
  instructionSheet["!cols"] = [{ wch: 92 }];
  xlsx.utils.book_append_sheet(workbook, instructionSheet, "Instructions");
  xlsx.writeFile(workbook, path.join(root, template.filename));
}

console.log(`Built ${templates.length} template workbooks in ${root}`);
