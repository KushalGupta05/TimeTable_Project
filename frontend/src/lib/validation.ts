import type { Faculty, Room, StudentGroup, Subject } from "../types";

export function validatePreFlight(
  facultyQueryData: Faculty[] | undefined,
  groupsQueryData: StudentGroup[] | undefined,
  roomsQueryData: Room[] | undefined,
  subjectsQueryData: Subject[] | undefined,
  targetDept: string
): Array<{ tone: "success" | "warning" | "danger"; message: string }> {
  let subjects = subjectsQueryData ?? [];
  let faculty = facultyQueryData ?? [];
  let rooms = roomsQueryData ?? [];
  let groups = groupsQueryData ?? [];

  if (targetDept) {
    subjects = subjects.filter((s) => s.department_id === targetDept);
    groups = groups.filter((g) => g.department_id === targetDept);
  }

  const subjectNames = new Set(subjects.map((subject) => subject.name));
  const theoryRooms = rooms.filter((room) => room.room_type === "Theory" || room.room_type === "Both");
  const labRooms = rooms.filter((room) => room.room_type === "Lab" || room.room_type === "Both");
  const rows: Array<{ tone: "success" | "warning" | "danger"; message: string }> = [];

  rows.push({
    tone: faculty.length ? "success" : "danger",
    message: faculty.length
      ? `Faculty qualification coverage: ${faculty.length} faculty records available`
      : "ERROR: add faculty records before generation.",
  });

  const missingCurriculum = groups.filter((group) => group.subjects.length === 0);
  rows.push({
    tone: missingCurriculum.length ? "warning" : "success",
    message: missingCurriculum.length
      ? `${missingCurriculum.length} groups still need assigned subjects.`
      : "All student groups have assigned curriculum subjects.",
  });

  const roomErrors = groups.filter(
    (group) => !theoryRooms.some((room) => room.capacity >= group.size),
  );
  rows.push({
    tone: roomErrors.length ? "danger" : "success",
    message: roomErrors.length
      ? `ERROR: ${roomErrors[0].name} does not fit any theory-capable room.`
      : "Theory room capacity is compatible with all sections.",
  });

  const labProblems = groups.filter((group) => {
    return subjects.some((subject) => {
      if (!group.subjects.includes(subject.name) || !subject.lab_credits) return false;
      const size = Math.ceil(group.size / (subject.lab_batches ?? group.num_batches));
      return !labRooms.some((room) => room.capacity >= size);
    });
  });
  rows.push({
    tone: labProblems.length ? "danger" : "success",
    message: labProblems.length
      ? `ERROR: no lab room can hold a ${labProblems[0].name} batch.`
      : "Lab room capacity looks ready for all practical batches.",
  });

  const uncovered = groups.flatMap((group) =>
    group.subjects.filter(
      (subjectName) =>
        subjectNames.has(subjectName) &&
        !faculty.some((member) => member.qualified_subjects.includes(subjectName)),
    ),
  );
  rows.push({
    tone: uncovered.length ? "warning" : "success",
    message: uncovered.length
      ? `Warning: some subjects may lack qualified faculty coverage (${Array.from(new Set(uncovered)).slice(0, 2).join(", ")}).`
      : "Every scheduled subject has at least one qualified faculty member.",
  });

  return rows;
}
