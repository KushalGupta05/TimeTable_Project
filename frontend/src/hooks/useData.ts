import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";

import { ApiError, apiJson } from "../lib/api";
import { getAccessToken } from "../lib/session";
import type {
  Analytics,
  BacklogStudent,
  Department,
  Faculty,
  JobOut,
  Room,
  StudentGroup,
  Subject,
  TimetableEntry,
} from "../types";
import { useAuth } from "../auth";
import { useWorkspace } from "../workspace";

export function useDepartments() {
  const hasToken = Boolean(getAccessToken());
  return useQuery({
    queryKey: ["departments"],
    queryFn: () => apiJson<Department[]>("/departments"),
    enabled: hasToken,
  });
}

export function useSubjects() {
  const { currentSessionId } = useWorkspace();
  const hasToken = Boolean(getAccessToken());
  return useQuery({
    queryKey: ["subjects", currentSessionId],
    queryFn: () => apiJson<Subject[]>("/subjects"),
    enabled: Boolean(currentSessionId) && hasToken,
  });
}

export function useFaculty() {
  const { currentSessionId } = useWorkspace();
  const hasToken = Boolean(getAccessToken());
  return useQuery({
    queryKey: ["faculty", currentSessionId],
    queryFn: () => apiJson<Faculty[]>("/faculty"),
    enabled: Boolean(currentSessionId) && hasToken,
  });
}

export function useRooms() {
  const { currentSessionId } = useWorkspace();
  const hasToken = Boolean(getAccessToken());
  return useQuery({
    queryKey: ["rooms", currentSessionId],
    queryFn: () => apiJson<Room[]>("/rooms"),
    enabled: Boolean(currentSessionId) && hasToken,
  });
}

export function useGroups() {
  const { currentSessionId } = useWorkspace();
  const hasToken = Boolean(getAccessToken());
  return useQuery({
    queryKey: ["groups", currentSessionId],
    queryFn: () => apiJson<StudentGroup[]>("/student-groups"),
    enabled: Boolean(currentSessionId) && hasToken,
  });
}

export function useBacklogStudents() {
  const { currentSessionId } = useWorkspace();
  const hasToken = Boolean(getAccessToken());
  return useQuery({
    queryKey: ["backlogStudents", currentSessionId],
    queryFn: () => apiJson<BacklogStudent[]>("/backlog-students"),
    enabled: Boolean(currentSessionId) && hasToken,
  });
}

export function useJobs(limit = 10, refetchInterval?: number | false) {
  const { currentSessionId } = useWorkspace();
  const hasToken = Boolean(getAccessToken());
  return useQuery({
    queryKey: ["jobs", currentSessionId, limit],
    queryFn: () => apiJson<JobOut[]>(`/jobs?limit=${limit}`),
    enabled: Boolean(currentSessionId) && hasToken,
    refetchInterval,
  });
}

export function useJob(
  jobId: string | undefined,
  refetchInterval?: number | false | ((job: JobOut | undefined) => number | false),
) {
  const { currentSessionId } = useWorkspace();
  const hasToken = Boolean(getAccessToken());
  return useQuery({
    queryKey: ["job", currentSessionId, jobId],
    queryFn: () => apiJson<JobOut>(`/jobs/${jobId}`),
    enabled: Boolean(jobId) && Boolean(currentSessionId) && hasToken,
    retry: (failureCount, error) => {
      if ((error as any)?.status === 401 || (error as any)?.status === 404) {
        return false;
      }
      return failureCount < 1;
    },
    refetchInterval:
      typeof refetchInterval === "function"
        ? (query) => {
            if (query.state.error) {
              return false;
            }
            return refetchInterval(query.state.data as JobOut | undefined);
          }
        : refetchInterval,
  });
}

export function useTimetable(jobId: string | undefined, enabled = true) {
  const { user } = useAuth();
  const { currentSessionId } = useWorkspace();
  const hasToken = Boolean(getAccessToken());
  return useQuery({
    queryKey: ["job", currentSessionId, jobId, "timetable", user?.tenant_id, user?.id],
    queryFn: () => apiJson<TimetableEntry[]>(`/jobs/${jobId}/timetable`),
    enabled: Boolean(jobId) && enabled && Boolean(currentSessionId) && hasToken,
    staleTime: 5 * 60_000,
    retry: (failureCount, error) => {
      if ((error as any)?.status === 401 || (error as any)?.status === 404) {
        return false;
      }
      return failureCount < 1;
    },
  });
}

export function useAnalytics(jobId: string | undefined, enabled = true) {
  const { currentSessionId } = useWorkspace();
  const hasToken = Boolean(getAccessToken());
  return useQuery({
    queryKey: ["job", currentSessionId, jobId, "analytics"],
    queryFn: () => apiJson<Analytics>(`/jobs/${jobId}/analytics`),
    enabled: Boolean(jobId) && enabled && Boolean(currentSessionId) && hasToken,
    staleTime: 5 * 60_000,
    retry: (failureCount, error) => {
      if ((error as any)?.status === 401 || (error as any)?.status === 404) {
        return false;
      }
      return failureCount < 1;
    },
  });
}

export function useLatestCompletedJob(limit = 10) {
  const jobsQuery = useJobs(limit);
  const latestCompleted = useMemo(
    () => jobsQuery.data?.find((job) => job.status === "DONE" || job.status === "FEASIBLE") ?? null,
    [jobsQuery.data],
  );
  return { ...jobsQuery, latestCompleted };
}
