"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";

import { AccountLoadError } from "@/components/account-load-error";
import { ActivityHistory } from "@/components/activity-history";
import { AppNav } from "@/components/app-nav";
import { FastingCalculator } from "@/components/fasting-calculator";
import { FastingTrackingWidget } from "@/components/fasting-tracking-widget";
import { TodayFast } from "@/components/today-fast";
import { PrayerSection } from "@/components/prayer-section";
import { Link } from "@/i18n/navigation";
import { useProfile } from "@/lib/use-profile";

export default function DashboardPage() {
  const t = useTranslations("dashboard");
  const tNav = useTranslations("nav");
  const state = useProfile();

  const [hasSaved,setHasSaved] = useState(false);
  const [calendarKey,setCalendarKey] = useState(0);
  const [fastingRefreshKey, setFastingRefreshKey] = useState(0);

  if (state.status === "error") return <AccountLoadError />;

  if (state.status !== "ready") {
    return null;
  }

  const fastingHasData = hasSaved || state.profile.fasting_missed_days > 0
    || state.profile.fasting_completed_days > 0;
  const name = state.profile.username ?? String(state.profile.telegram_id);

  return (
    <>
      <AppNav />
      <main className="mx-auto max-w-2xl space-y-1 px-3 py-3 max-[350px]:px-1.5 sm:space-y-6 sm:px-6 sm:py-6">
        <h1 className="break-words text-base font-semibold text-foreground sm:text-2xl">{t("welcome", { name })}</h1>

        <TodayFast key={calendarKey} onChange={()=>setFastingRefreshKey(k=>k+1)} />
        <PrayerSection gender={state.profile.gender} />

        <section aria-labelledby="fasting-heading" className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-x-2 sm:gap-x-4">
            <h2 id="fasting-heading" className="mr-auto text-xl font-semibold text-foreground">{tNav("fasting")}</h2>
            <ActivityHistory section="fasting" />
            {fastingHasData && (
              <Link href="/fasting" className="px-1 text-sm font-medium underline decoration-primary-400/70 underline-offset-4 hover:decoration-current">
                {t("recalculate")}
              </Link>
            )}
          </div>
          <FastingTrackingWidget onChange={()=>setCalendarKey(k=>k+1)} refreshKey={fastingRefreshKey} />
          {fastingHasData === false && (
            <FastingCalculator onSaved={() => {setHasSaved(true);setFastingRefreshKey(k=>k+1);setCalendarKey(k=>k+1);}} />
          )}
        </section>
      </main>
    </>
  );
}
