import { apiFetch } from "./api-client";
import type { AuthUser } from "./auth";

export type Profile = AuthUser & {
  gender: string | null;
  birth_date: string | null;
  city: string | null;
  prayer_start_date: string | null;
  adult_date: string | null;
  fasting_missed_days: number;
  fasting_completed_days: number;
  fasting_remaining_days: number;
  hayd_average_days: number | null;
  childbirth_count: number;
  notifications_enabled: boolean;
};

export function fetchProfile() {
  return apiFetch<Profile>("/profile");
}

export function updateProfile(payload: { gender?: string; birth_date?: string; city?: string }) {
  return apiFetch<Profile>("/profile", { method: "PATCH", body: JSON.stringify(payload) });
}

export function completeRegistration(payload: {
  gender: string;
  birth_date: string;
  city?: string;
  adult_date: string;
}) {
  return apiFetch<Profile>("/profile/complete-registration", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateNotifications(enabled: boolean) {
  return apiFetch<Profile>("/profile/notifications", {
    method: "PATCH",
    body: JSON.stringify({ enabled }),
  });
}

export function updateLanguage(language_code: string) {
  return apiFetch<Profile>("/profile/language", {
    method: "PATCH",
    body: JSON.stringify({ language_code }),
  });
}

/** Mirrors registration.py's calculate_lunar_adult_date() so bot and site agree. */
export function calculateLunarAdultDate(birthDateIso: string, gender: "male" | "female"): string {
  const LUNAR_YEAR_DAYS = 354.37;
  const lunarYears = gender === "female" ? 9 : 12;
  const totalLunarDays = Math.trunc(lunarYears * LUNAR_YEAR_DAYS);

  const birthDate = new Date(birthDateIso);
  birthDate.setDate(birthDate.getDate() + totalLunarDays);
  return birthDate.toISOString().slice(0, 10);
}

/** Mirrors registration.py's get_lunar_age() validation (8-100 lunar years). */
export function lunarAgeYears(birthDateIso: string): number {
  const daysLived = (Date.now() - new Date(birthDateIso).getTime()) / 86_400_000;
  return Math.floor(daysLived / 354);
}
