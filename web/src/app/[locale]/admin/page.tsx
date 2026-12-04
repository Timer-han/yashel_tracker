"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";

import { AccountLoadError } from "@/components/account-load-error";
import { AppNav } from "@/components/app-nav";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { addAdmin, fetchAdmins, removeAdmin, type AdminItem } from "@/lib/admin";
import { ApiRequestError } from "@/lib/api-client";
import { useCurrentUser } from "@/lib/use-current-user";

export default function AdminPage() {
  const t = useTranslations("admin");
  const state = useCurrentUser();

  const [admins, setAdmins] = useState<AdminItem[] | null>(null);
  const [telegramId, setTelegramId] = useState("");
  const [role, setRole] = useState<"moderator" | "admin">("moderator");
  const [error, setError] = useState<string | null>(null);

  const authorized = state.status === "authenticated" && state.user.role === "admin";

  async function reload() {
    setAdmins(await fetchAdmins());
  }

  useEffect(() => {
    if (!authorized) return;
    let ignore = false;
    fetchAdmins().then((data) => {
      if (!ignore) setAdmins(data);
    });
    return () => {
      ignore = true;
    };
  }, [authorized]);

  if (state.status === "error") return <AccountLoadError />;

  if (state.status !== "authenticated") {
    return null;
  }

  if (!authorized) {
    return (
      <>
        <AppNav />
        <main className="mx-auto max-w-2xl px-6 py-12">
          <p className="text-red-400">{t("accessDenied")}</p>
        </main>
      </>
    );
  }

  async function handleAdd() {
    setError(null);
    try {
      await addAdmin(Number(telegramId), role);
      setTelegramId("");
      await reload();
    } catch (err) {
      const key = err instanceof ApiRequestError ? err.detail ?? "generic" : "generic";
      setError(t(`errors.${key}`));
    }
  }

  async function handleRemove(id: number) {
    setError(null);
    try {
      await removeAdmin(id);
      await reload();
    } catch (err) {
      const key = err instanceof ApiRequestError ? err.detail ?? "generic" : "generic";
      setError(t(`errors.${key}`));
    }
  }

  return (
    <>
      <AppNav />
      <main className="mx-auto max-w-2xl space-y-6 px-6 py-12">
        <h1 className="text-2xl font-semibold text-foreground">{t("title")}</h1>

        <Card>
          <h2 className="text-lg font-medium text-foreground">{t("addTitle")}</h2>
          <div className="mt-3 flex gap-2">
            <input
              value={telegramId}
              onChange={(event) => setTelegramId(event.target.value)}
              placeholder={t("telegramIdLabel")}
              inputMode="numeric"
              className="flex-1 rounded-lg border border-border bg-surface-raised px-3 py-2 text-foreground outline-none focus:border-primary-500"
            />
            <select
              value={role}
              onChange={(event) => setRole(event.target.value as "moderator" | "admin")}
              className="rounded-lg border border-border bg-surface-raised px-3 py-2 text-foreground outline-none focus:border-primary-500"
            >
              <option value="moderator">{t("roleModerator")}</option>
              <option value="admin">{t("roleAdmin")}</option>
            </select>
          </div>
          <Button className="mt-3 w-full" disabled={!telegramId} onClick={handleAdd}>
            {t("addButton")}
          </Button>
          {error && <p className="mt-2 text-sm text-red-400">{error}</p>}
        </Card>

        <Card>
          <h2 className="text-lg font-medium text-foreground">{t("listTitle")}</h2>
          {admins && admins.length === 0 && <p className="mt-2 text-sm text-muted">{t("noAdmins")}</p>}
          <div className="mt-3 space-y-2">
            {admins?.map((admin) => (
              <div
                key={admin.telegram_id}
                className="flex items-center justify-between rounded-lg border border-border bg-surface-raised px-4 py-2.5"
              >
                <div>
                  <p className="text-sm font-medium text-foreground">{admin.telegram_id}</p>
                  <p className="text-xs text-muted">
                    {admin.role === "admin" ? t("roleAdmin") : t("roleModerator")}
                  </p>
                </div>
                <Button variant="secondary" onClick={() => handleRemove(admin.telegram_id)}>
                  {t("removeButton")}
                </Button>
              </div>
            ))}
          </div>
        </Card>
      </main>
    </>
  );
}
