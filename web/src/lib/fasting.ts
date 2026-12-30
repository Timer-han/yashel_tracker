import { apiFetch } from "./api-client";

export type FastingCalcResult = {
  total_days: number;
  excluded_days: number;
  fasting_days: number;
  details: string;
  years?: number | null;
};

export type FastingStatus = {
  fasting_missed_days: number;
  fasting_completed_days: number;
  fasting_remaining_days: number;
};

export function calculateFastingBetweenDates(start_date: string, end_date: string) {
  return apiFetch<FastingCalcResult>("/fasting/calculate/between-dates", {
    method: "POST",
    body: JSON.stringify({ start_date, end_date }),
  });
}

export function calculateFastingByYears(years: number) {
  return apiFetch<FastingCalcResult>("/fasting/calculate/by-years", {
    method: "POST",
    body: JSON.stringify({ years }),
  });
}

export function fetchFastingStatus() {
  return apiFetch<FastingStatus>("/fasting");
}

export function updateFastingMissed(change: number) {
  return apiFetch<FastingStatus>("/fasting/missed", {
    method: "POST",
    body: JSON.stringify({ change }),
  });
}

export function updateFastingCompleted(change: number) {
  return apiFetch<FastingStatus>("/fasting", {
    method: "PATCH",
    body: JSON.stringify({ change }),
  });
}

export type FastingHistoryItem = {
  id: number;
  created_at: string;
  source: "bot" | "web";
  action: "completed" | "missed" | "calculation" | "manual" | "reset";
  missed_before: number;
  missed_after: number;
  completed_before: number;
  completed_after: number;
};

export function fetchFastingHistory(limit: number, beforeId?: number, signal?: AbortSignal) {
  const params = new URLSearchParams({ limit: String(limit) });
  if (beforeId !== undefined) params.set("before_id", String(beforeId));
  return apiFetch<FastingHistoryItem[]>(`/fasting/history?${params}`, { signal, cache: "no-store" });
}

export function saveFastingTotal(missed: number, previous: FastingStatus, resetCompleted: boolean) {
  return apiFetch<FastingStatus>("/fasting", {
    method: "PUT",
    body: JSON.stringify({
      missed,
      expected_missed: previous.fasting_missed_days,
      expected_completed: previous.fasting_completed_days,
      reset_completed: resetCompleted,
    }),
  });
}
