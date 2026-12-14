import { apiFetch } from "./api-client";

export const PRAYER_TYPES = [
  "fajr",
  "zuhr",
  "asr",
  "maghrib",
  "isha",
  "witr",
  "zuhr_safar",
  "asr_safar",
  "isha_safar",
] as const;

export type PrayerType = (typeof PRAYER_TYPES)[number];

export type PrayerItem = {
  prayer_type: string;
  total_missed: number;
  completed: number;
  remaining: number;
};

export type PrayerHistoryItem = {
  prayer_type: string;
  action: string;
  amount: number;
  previous_value: number;
  new_value: number;
  comment: string | null;
};

export function calculateMaleSimple(maturity_date: string, prayer_start_date: string) {
  return apiFetch<{ counts: Record<string, number> }>("/prayers/calculate/male-simple", {
    method: "POST",
    body: JSON.stringify({ maturity_date, prayer_start_date }),
  });
}

export function calculateFemaleComplex(payload: {
  maturity_date: string;
  prayer_start_date: string;
  regular_cycle: boolean;
  hayd_data: { use_total: boolean; average_hayd?: number; total_hayd_days?: number };
}) {
  return apiFetch<{ counts: Record<string, number> }>("/prayers/calculate/female-complex", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function setPrayers(prayers: Record<string, number>, expectedTotals: Record<string, number>) {
  return apiFetch<{ ok: boolean }>("/prayers/set", {
    method: "POST",
    body: JSON.stringify({ prayers, expected_totals: expectedTotals }),
  });
}

export function fetchPrayers() {
  return apiFetch<PrayerItem[]>("/prayers");
}

export function updatePrayerCount(prayerType: string, change: number) {
  return apiFetch<{ ok: boolean }>(`/prayers/${prayerType}`, {
    method: "PATCH",
    body: JSON.stringify({ change }),
  });
}

export function resetPrayers() {
  return apiFetch<{ ok: boolean }>("/prayers", { method: "DELETE" });
}

export function fetchPrayerHistory() {
  return apiFetch<PrayerHistoryItem[]>("/prayers/history");
}
