import { apiFetch } from "./api-client";

export type AdminItem = {
  telegram_id: number;
  role: string;
  added_by: number;
  is_active: boolean;
};

export function fetchAdmins() {
  return apiFetch<AdminItem[]>("/admin/admins");
}

export function addAdmin(telegram_id: number, role: "admin" | "moderator") {
  return apiFetch<AdminItem>("/admin/admins", {
    method: "POST",
    body: JSON.stringify({ telegram_id, role }),
  });
}

export function removeAdmin(telegram_id: number) {
  return apiFetch<{ ok: boolean }>(`/admin/admins/${telegram_id}`, { method: "DELETE" });
}
