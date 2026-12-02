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
