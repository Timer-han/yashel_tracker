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
  id: number;
  created_at: string;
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

export type PregnancyEvent = {
  date: string;
  conception_date: string;
  nifas_days: number;
  hayd_after?: number;
  cycle_length_after?: number;
  cycle_resume_date?: string;
};

export type FemaleCalculation = {
  maturity_date: string;
  prayer_start_date: string;
  regular_cycle: boolean;
  hayd_data: {
    use_total: boolean;
    average_hayd?: number;
    cycle_length?: number;
    total_hayd_days?: number;
    sample?: { cycles: number; hayd_days: number; days: number };
  };
  births_data: PregnancyEvent[];
  miscarriages_data: PregnancyEvent[];
  menopause_date?: string;
  on_time: Record<string, number>;
};

export type FemaleResult = {
  counts: Record<string, number>;
  period_days: number;
  eligible_days: number;
  nifas_days: number;
  hayd_days: number;
  estimated: boolean;
  used_default_cycle: boolean;
  on_time: Record<string, number>;
  reserve: Record<string, number>;
};

export function calculateFemaleComplex(payload: FemaleCalculation) {
  return apiFetch<FemaleResult>("/prayers/calculate/female-complex", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function calculateMissedDays(days: number) {
  return apiFetch<{ counts: Record<string, number> }>("/prayers/calculate/missed-days", {
    method: "POST",
    body: JSON.stringify({ days }),
  });
}

export function savePrayerTotals(
  prayers: Record<string, number>,
  expectedTotals: Record<string, number>,
  individual: boolean,
  resetCompletedFrom?: Record<string, number>,
) {
  return apiFetch<{ ok: boolean }>(individual ? "/prayers" : "/prayers/set", {
    method: individual ? "PUT" : "POST",
    body: JSON.stringify({
      prayers,
      expected_totals: expectedTotals,
      reset_completed_from: resetCompletedFrom,
    }),
  });
}

export function fetchPrayers() {
  return apiFetch<PrayerItem[]>("/prayers");
}

export function markPrayer(prayerType: PrayerType, action: "complete" | "miss") {
  const missed = action === "miss";
  return apiFetch<{ ok: boolean; mark_id: number }>(`/prayers/${prayerType}${missed ? "/missed" : ""}`, {
    method: missed ? "POST" : "PATCH",
    body: JSON.stringify(missed ? { amount: 1 } : { change: 1 }),
  });
}

export function undoPrayerMark(prayerType: PrayerType, markId: number) {
  return apiFetch<{ ok: boolean }>(`/prayers/${prayerType}/undo/${markId}`, { method: "POST" });
}

export function resetPrayers(prayers: PrayerItem[]) {
  const counts = Object.fromEntries(prayers.map((p) => [p.prayer_type, [p.total_missed, p.completed]]));
  return apiFetch<{ ok: boolean }>("/prayers", {
    method: "DELETE",
    body: JSON.stringify({ expected_counts: counts }),
  });
}

export function fetchPrayerHistory(limit = 50, beforeId?: number, signal?: AbortSignal) {
  const params = new URLSearchParams({ limit: String(limit) });
  if (beforeId !== undefined) params.set("before_id", String(beforeId));
  return apiFetch<PrayerHistoryItem[]>(`/prayers/history?${params}`, { signal, cache: "no-store" });
}
