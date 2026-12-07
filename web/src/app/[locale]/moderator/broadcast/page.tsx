"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";

import { AccountLoadError } from "@/components/account-load-error";
import { AppNav } from "@/components/app-nav";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { sendBroadcast } from "@/lib/moderator";
import { useCurrentUser } from "@/lib/use-current-user";

export default function BroadcastPage() {
  const t = useTranslations("moderator");
  const tCommon = useTranslations("common");
  const state = useCurrentUser();

  const [messageText, setMessageText] = useState("");
  const [gender, setGender] = useState("");
  const [city, setCity] = useState("");
  const [minAge, setMinAge] = useState("");
  const [maxAge, setMaxAge] = useState("");
  const [excludeDisabled, setExcludeDisabled] = useState(false);
  const [result, setResult] = useState<{ sent: number; errors: number; total_users: number } | null>(null);
  const [sending, setSending] = useState(false);

  if (state.status === "error") return <AccountLoadError />;

  if (state.status !== "authenticated") {
    return null;
  }

  if (state.user.role !== "moderator" && state.user.role !== "admin") {
    return (
      <>
        <AppNav />
        <main className="mx-auto max-w-2xl px-6 py-12">
          <p className="text-red-400">{t("accessDenied")}</p>
        </main>
      </>
    );
  }

  async function handleSend() {
    setSending(true);
    try {
      const response = await sendBroadcast({
        message_text: messageText,
        gender: gender || undefined,
        city: city || undefined,
        min_age: minAge ? Number(minAge) : undefined,
        max_age: maxAge ? Number(maxAge) : undefined,
        exclude_disabled_notifications: excludeDisabled,
      });
      setResult(response);
    } finally {
      setSending(false);
    }
  }

  return (
    <>
      <AppNav />
      <main className="mx-auto max-w-2xl space-y-6 px-6 py-12">
        <h1 className="text-2xl font-semibold text-foreground">{t("broadcastTitle")}</h1>

        <Card>
          <h2 className="text-lg font-medium text-foreground">{t("filtersTitle")}</h2>
          <div className="mt-3 grid grid-cols-2 gap-3">
            <div>
              <label className="text-sm text-foreground">{t("genderFilterLabel")}</label>
              <select
                value={gender}
                onChange={(event) => setGender(event.target.value)}
                className="mt-1 w-full rounded-lg border border-border bg-surface-raised px-3 py-2 text-foreground outline-none focus:border-primary-500"
              >
                <option value="">{t("anyOption")}</option>
                <option value="male">{tCommon("male")}</option>
                <option value="female">{tCommon("female")}</option>
              </select>
            </div>
            <div>
              <label className="text-sm text-foreground">{t("cityFilterLabel")}</label>
              <input
                value={city}
                onChange={(event) => setCity(event.target.value)}
                className="mt-1 w-full rounded-lg border border-border bg-surface-raised px-3 py-2 text-foreground outline-none focus:border-primary-500"
              />
            </div>
            <div>
              <label className="text-sm text-foreground">{t("minAgeLabel")}</label>
              <input
                type="number"
                value={minAge}
                onChange={(event) => setMinAge(event.target.value)}
                className="mt-1 w-full rounded-lg border border-border bg-surface-raised px-3 py-2 text-foreground outline-none focus:border-primary-500"
              />
            </div>
            <div>
              <label className="text-sm text-foreground">{t("maxAgeLabel")}</label>
              <input
                type="number"
                value={maxAge}
                onChange={(event) => setMaxAge(event.target.value)}
                className="mt-1 w-full rounded-lg border border-border bg-surface-raised px-3 py-2 text-foreground outline-none focus:border-primary-500"
              />
            </div>
          </div>
          <div className="mt-3 flex items-center gap-2">
            <input
              id="exclude-disabled"
              type="checkbox"
              checked={excludeDisabled}
              onChange={(event) => setExcludeDisabled(event.target.checked)}
            />
            <label htmlFor="exclude-disabled" className="text-sm text-foreground">
              {t("excludeDisabledLabel")}
            </label>
          </div>
        </Card>

        <Card>
          <label className="text-sm text-foreground">{t("messageLabel")}</label>
          <textarea
            value={messageText}
            onChange={(event) => setMessageText(event.target.value)}
            rows={5}
            className="mt-1 w-full rounded-lg border border-border bg-surface-raised px-3 py-2 text-foreground outline-none focus:border-primary-500"
          />
          <Button className="mt-4 w-full" disabled={!messageText || sending} onClick={handleSend}>
            {t("sendButton")}
          </Button>

          {result && (
            <p className="mt-3 text-sm text-primary-300">
              {t("resultLabel", { sent: result.sent, total: result.total_users, errors: result.errors })}
            </p>
          )}
        </Card>
      </main>
    </>
  );
}
