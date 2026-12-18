"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";

import { AccountLoadError } from "@/components/account-load-error";
import { AppNav } from "@/components/app-nav";
import { FastingCalculator } from "@/components/fasting-calculator";
import { FastingTrackingWidget } from "@/components/fasting-tracking-widget";
import { PrayerSection } from "@/components/prayer-section";
import { Link } from "@/i18n/navigation";
import { fetchFastingStatus } from "@/lib/fasting";
import { useProfile } from "@/lib/use-profile";

export default function DashboardPage() {
  const t = useTranslations("dashboard");
  const tNav = useTranslations("nav");
  const state = useProfile();

  const [fastingHasData, setFastingHasData] = useState<boolean | null>(null);
  const [fastingRefreshKey, setFastingRefreshKey] = useState(0);

  useEffect(() => {
    if (state.status !== "ready") return;
    let ignore = false;

    fetchFastingStatus().then((status) => {
      if (!ignore) setFastingHasData(status.fasting_missed_days > 0);
    });

    return () => {
      ignore = true;
    };
  }, [state.status, fastingRefreshKey]);

  if (state.status === "error") return <AccountLoadError />;

  if (state.status !== "ready") {
    return null;
  }

  const name = state.profile.username ?? String(state.profile.telegram_id);

  return (
    <>
      <AppNav />
      <main className="mx-auto max-w-2xl space-y-1 px-3 py-3 max-[350px]:px-1.5 sm:space-y-6 sm:px-6 sm:py-6">
        <h1 className="break-words text-base font-semibold text-foreground sm:text-2xl">{t("welcome", { name })}</h1>

        <PrayerSection gender={state.profile.gender} />

        <section className="space-y-3">
          <div className="flex items-baseline justify-between">
            <h2 className="text-lg font-semibold text-primary-400">{tNav("fasting")}</h2>
            {fastingHasData && (
              <Link href="/fasting" className="text-xs text-muted transition-colors hover:text-gold-500">
                {t("recalculate")}
              </Link>
            )}
          </div>
          {fastingHasData === null ? null : fastingHasData ? (
            <FastingTrackingWidget refreshKey={fastingRefreshKey} />
          ) : (
            <FastingCalculator onSaved={() => setFastingRefreshKey((key) => key + 1)} />
          )}
        </section>
      </main>
    </>
  );
}
