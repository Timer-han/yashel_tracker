"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";

import { AccountLoadError } from "@/components/account-load-error";
import { AppNav } from "@/components/app-nav";
import { FastingCalculator } from "@/components/fasting-calculator";
import { FastingTrackingWidget } from "@/components/fasting-tracking-widget";
import { PrayerCalculator } from "@/components/prayer-calculator";
import { PrayerTrackingGrid } from "@/components/prayer-tracking-grid";
import { Link } from "@/i18n/navigation";
import { fetchFastingStatus } from "@/lib/fasting";
import { fetchPrayers } from "@/lib/prayers";
import { useProfile } from "@/lib/use-profile";

export default function DashboardPage() {
  const t = useTranslations("dashboard");
  const tNav = useTranslations("nav");
  const state = useProfile();

  const [prayersHaveData, setPrayersHaveData] = useState<boolean | null>(null);
  const [fastingHasData, setFastingHasData] = useState<boolean | null>(null);
  const [prayerRefreshKey, setPrayerRefreshKey] = useState(0);
  const [fastingRefreshKey, setFastingRefreshKey] = useState(0);

  useEffect(() => {
    if (state.status !== "ready") return;
    let ignore = false;

    fetchPrayers().then((prayers) => {
      if (!ignore) setPrayersHaveData(prayers.some((p) => p.total_missed > 0));
    });
    fetchFastingStatus().then((status) => {
      if (!ignore) setFastingHasData(status.fasting_missed_days > 0);
    });

    return () => {
      ignore = true;
    };
    // prayerRefreshKey/fastingRefreshKey deliberately re-run this check after a
    // calculator saves, so the section flips from "calculate" to "track" live.
  }, [state.status, prayerRefreshKey, fastingRefreshKey]);

  if (state.status === "error") return <AccountLoadError />;

  if (state.status !== "ready") {
    return null;
  }

  const name = state.profile.username ?? String(state.profile.telegram_id);

  return (
    <>
      <AppNav />
      <main className="mx-auto max-w-2xl space-y-10 px-6 py-12">
        <h1 className="text-2xl font-semibold text-foreground">{t("welcome", { name })}</h1>

        <section className="space-y-3">
          <div className="flex items-baseline justify-between">
            <h2 className="text-lg font-semibold text-primary-400">{tNav("prayers")}</h2>
            {prayersHaveData && (
              <Link href="/prayers" className="text-xs text-muted transition-colors hover:text-gold-500">
                {t("recalculate")}
              </Link>
            )}
          </div>
          {prayersHaveData === null ? null : prayersHaveData ? (
            <PrayerTrackingGrid refreshKey={prayerRefreshKey} />
          ) : (
            <PrayerCalculator
              gender={state.profile.gender}
              onSaved={() => setPrayerRefreshKey((key) => key + 1)}
            />
          )}
        </section>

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
