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
