"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";

import { AccountLoadError } from "@/components/account-load-error";
import { ActivityHistory } from "@/components/activity-history";
import { AppNav } from "@/components/app-nav";
import { FastingCalculator } from "@/components/fasting-calculator";
import { FastingTrackingWidget } from "@/components/fasting-tracking-widget";
import { useCurrentUser } from "@/lib/use-current-user";

export default function FastingPage() {
  const t = useTranslations("fasting");
  const state = useCurrentUser();
  const [refreshKey, setRefreshKey] = useState(0);

  if (state.status === "error") return <AccountLoadError />;

  if (state.status !== "authenticated") {
    return null;
  }

  return (
    <>
      <AppNav />
      <main className="mx-auto max-w-2xl space-y-6 px-6 py-12">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h1 className="text-2xl font-semibold text-foreground">{t("title")}</h1>
          <ActivityHistory section="fasting" />
        </div>
        <FastingCalculator onSaved={() => setRefreshKey((key) => key + 1)} />
        <FastingTrackingWidget refreshKey={refreshKey} />
      </main>
    </>
  );
}
