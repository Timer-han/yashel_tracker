import { apiFetch } from "./api-client";

export type UserStatistics = {
  total_missed: number;
  total_completed: number;
  total_remaining: number;
  prayers: Record<string, { total: number; completed: number; remaining: number }>;
};

export function fetchMyStatistics() {
  return apiFetch<UserStatistics>("/statistics/me");
}

export function exportMyData() {
  return apiFetch<Record<string, unknown>>("/statistics/export");
}

export type DayStatus = "regular" | "kaffarat" | "skip" | "observed" | "missed";
export type DayKind = DayStatus | "recorded" | "counted";
export type Period = [string, string, string];
export type CalendarAction = DayStatus | "clear" | "start" | "cancel" | "create" | "archive" | "restore" | "restart";
export type Attempt = {
  until: string; problem: string | null; skip: string | null; marked: string[];
  id: number; start: string; first: string; end: string; streak: number;
  runs: { first: string; last: string; length: number }[];
};
export type Kaffarat = {
  id: number; number: number; title: string | null; archived: boolean;
  attempts: Attempt[]; progress: Attempt | null;
};
export type CalendarOptions = { kaffarat_id?: number; quantity?: number; title?: string; include?: boolean };
export type FastCalendar = {
  today: string;
  revision: string;
  days: Record<string, DayKind>;
  totals: import("./fasting").FastingStatus;
  kaffarats: Kaffarat[];
  owners: Record<string, number>;
  slots: Record<string, number>;
};

export function fetchCalendar() {
  return apiFetch<{ periods: Period[]; prayers: Record<string, number>; fasting: FastCalendar }>("/statistics/calendar");
}

export function editCalendar(revision: string, action: CalendarAction, dates: string[], options: CalendarOptions = {}) {
  return apiFetch<FastCalendar>("/statistics/calendar", {
    method: "PUT", body: JSON.stringify({ revision, action, ...options, ...(action === "start" || action === "restart" ? { day: dates[0] } : { dates }) }),
  });
}

export function fetchFastingCalendar() {
  return apiFetch<{ periods: Period[]; fasting: FastCalendar }>("/statistics/fasting-calendar");
}
