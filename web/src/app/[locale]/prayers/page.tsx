"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";

import { AccountLoadError } from "@/components/account-load-error";
import { AppNav } from "@/components/app-nav";
import { PrayerCalculator } from "@/components/prayer-calculator";
import { PrayerTrackingGrid } from "@/components/prayer-tracking-grid";
import { useProfile } from "@/lib/use-profile";

export default function PrayersPage() {
  const t = useTranslations("prayers");
  const state = useProfile();
  const [refreshKey, setRefreshKey] = useState(0);

  if (state.status === "error") return <AccountLoadError />;

  if (state.status !== "ready") {
    return null;
  }

  return (
    <>
      <AppNav />
      <main className="mx-auto max-w-2xl space-y-6 px-6 py-12">
        <h1 className="text-2xl font-semibold text-foreground">{t("title")}</h1>
        <PrayerCalculator
          gender={state.profile.gender}
          onSaved={() => setRefreshKey((key) => key + 1)}
        />
        <PrayerTrackingGrid refreshKey={refreshKey} />
      </main>
    </>
  );
}
