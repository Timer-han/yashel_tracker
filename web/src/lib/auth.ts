import { apiFetch } from "./api-client";

/** Must match app/api/auth.py:SESSION_COOKIE_NAME on the backend. */
export const SESSION_COOKIE_NAME = "yashel_session";

export type AuthUser = {
  telegram_id: number;
  username: string | null;
  is_registered: boolean;
  role: string;
  language_code: string;
};

export type TelegramWidgetPayload = {
  id: number;
  first_name?: string;
  last_name?: string;
  username?: string;
  photo_url?: string;
  auth_date: number;
  hash: string;
};

export function loginWithTelegramWidget(payload: TelegramWidgetPayload) {
  return apiFetch<AuthUser>("/auth/telegram-widget", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function loginWithTelegramMiniApp(initData: string, signal: AbortSignal) {
  return apiFetch<AuthUser>("/auth/telegram-mini-app", {
    method: "POST",
    body: JSON.stringify({ init_data: initData }),
    signal,
  });
}

export function loginWithCode(code: string) {
  return apiFetch<AuthUser>("/auth/weblogin/verify", {
    method: "POST",
    body: JSON.stringify({ code }),
  });
}

export function fetchCurrentUser() {
  return apiFetch<AuthUser>("/auth/me");
}

export function logout() {
  return apiFetch<{ ok: boolean }>("/auth/logout", { method: "POST" });
}
