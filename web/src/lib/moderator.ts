import { apiFetch } from "./api-client";

export type GlobalStatistics = {
  total_users: number;
  prayer_statistics: Array<{
    prayer_type: string;
    total_missed: number;
    total_completed: number;
    total_remaining: number;
  }>;
  user_statistics: {
    total_registered: number;
    by_gender: Record<string, number>;
    by_city: Record<string, number>;
    by_age_group: Record<string, number>;
  };
};

export function fetchGlobalStatistics() {
  return apiFetch<GlobalStatistics>("/moderator/statistics");
}

export type PeriodStatistics = {
  start_date: string;
  end_date: string;
  new_accounts: number;
  prayer_users: number;
  prayer_events: number;
  completion_events: number;
};

export type StatisticsPeriod = { days: "7" | "30" | "90" } | { start_date: string; end_date: string };

export function fetchPeriodStatistics(period: StatisticsPeriod, signal: AbortSignal) {
  const query = new URLSearchParams(period);
  return apiFetch<PeriodStatistics>(`/moderator/statistics/period?${query}`, { signal });
}

export function sendBroadcast(payload: {
  message_text: string;
  gender?: string;
  city?: string;
  min_age?: number;
  max_age?: number;
  exclude_disabled_notifications?: boolean;
}) {
  return apiFetch<{ sent: number; errors: number; total_users: number }>("/moderator/broadcast", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
