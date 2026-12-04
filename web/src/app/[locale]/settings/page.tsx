"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";

import { AccountLoadError } from "@/components/account-load-error";
import { AppNav } from "@/components/app-nav";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { updateNotifications, updateProfile, type Profile } from "@/lib/profile";
import { useProfile } from "@/lib/use-profile";

export default function SettingsPage() {
  const state = useProfile();

  if (state.status === "error") return <AccountLoadError />;

  if (state.status !== "ready") {
    return null;
  }

  return (
    <>
      <AppNav />
      <SettingsForm profile={state.profile} />
    </>
  );
}

function SettingsForm({ profile }: { profile: Profile }) {
  const t = useTranslations("settings");
  const tCommon = useTranslations("common");

  // Initialized once from props on mount -- this component only mounts after the
  // profile has loaded, so there's no effect-driven sync needed.
  const [gender, setGender] = useState(profile.gender ?? "");
  const [city, setCity] = useState(profile.city ?? "");
  const [birthDate, setBirthDate] = useState(profile.birth_date ?? "");
  const [notificationsEnabled, setNotificationsEnabled] = useState(profile.notifications_enabled);
  const [saved, setSaved] = useState(false);

  async function handleSaveProfile() {
    await updateProfile({ gender, city, birth_date: birthDate });
    setSaved(true);
  }

  async function handleToggleNotifications() {
    const updated = await updateNotifications(!notificationsEnabled);
    setNotificationsEnabled(updated.notifications_enabled);
  }

  return (
    <main className="mx-auto max-w-2xl space-y-6 px-6 py-12">
      <h1 className="text-2xl font-semibold text-foreground">{t("title")}</h1>

      <Card>
        <h2 className="text-lg font-medium text-foreground">{t("profileTitle")}</h2>
        <div className="mt-4 space-y-3">
          <div>
            <label className="text-sm text-foreground">{t("genderLabel")}</label>
            <div className="mt-1 flex gap-2">
              <Button
                variant={gender === "male" ? "primary" : "secondary"}
                className="flex-1"
                onClick={() => setGender("male")}
              >
                {tCommon("male")}
              </Button>
              <Button
                variant={gender === "female" ? "primary" : "secondary"}
                className="flex-1"
                onClick={() => setGender("female")}
              >
                {tCommon("female")}
              </Button>
            </div>
          </div>
          <div>
            <label className="text-sm text-foreground">{t("birthDateLabel")}</label>
            <input
              type="date"
              value={birthDate}
              onChange={(event) => setBirthDate(event.target.value)}
              className="mt-1 w-full rounded-lg border border-border bg-surface-raised px-3 py-2 text-foreground outline-none focus:border-primary-500"
            />
          </div>
          <div>
            <label className="text-sm text-foreground">{t("cityLabel")}</label>
            <input
              value={city}
              onChange={(event) => setCity(event.target.value)}
              className="mt-1 w-full rounded-lg border border-border bg-surface-raised px-3 py-2 text-foreground outline-none focus:border-primary-500"
            />
          </div>
        </div>
        <Button
          className="mt-4 w-full"
          onClick={() => {
            handleSaveProfile();
          }}
        >
          {tCommon("save")}
        </Button>
        {saved && <p className="mt-2 text-sm text-primary-300">{t("savedMessage")}</p>}
      </Card>

      <Card>
        <h2 className="text-lg font-medium text-foreground">{t("notificationsTitle")}</h2>
        <div className="mt-3 flex items-center justify-between">
          <span className="text-sm text-foreground">{t("notificationsLabel")}</span>
          <Button variant="secondary" onClick={handleToggleNotifications}>
            {notificationsEnabled ? "✅" : "⬜️"}
          </Button>
        </div>
      </Card>
    </main>
  );
}
