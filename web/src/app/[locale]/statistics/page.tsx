"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";

import { AccountLoadError } from "@/components/account-load-error";
import { AppNav } from "@/components/app-nav";
import { ProgressBarRow } from "@/components/progress-bar-row";
import { ProgressRing } from "@/components/progress-ring";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ActivityCalendars } from "@/components/activity-calendars";
import { exportMyData, fetchMyStatistics, fetchCalendar, type UserStatistics } from "@/lib/statistics";
import { useCurrentUser } from "@/lib/use-current-user";

export default function StatisticsPage() {
  const t = useTranslations("statistics");
  const tPrayers = useTranslations("prayers");
  const tNav = useTranslations("nav");
  const state = useCurrentUser();
  const [stats, setStats] = useState<UserStatistics | null>(null);
  const [calendar, setCalendar] = useState<Awaited<ReturnType<typeof fetchCalendar>> | null>(null);
  const [failed, setFailed] = useState(false);
  const fasting = calendar?.fasting.totals;
  const common = useTranslations("common");

  async function refresh() {
    try {
      setCalendar(await fetchCalendar());
      setFailed(false);
    } catch {
      setFailed(true);
    }
  }

  useEffect(() => {
    if (state.status === "authenticated") {
      fetchMyStatistics().then(setStats).catch(() => setFailed(true));
      fetchCalendar().then(setCalendar).catch(() => setFailed(true));
    }
  }, [state.status]);

  if (state.status === "error") return <AccountLoadError />;

  if (state.status !== "authenticated") {
    return null;
  }

  async function handleExport() {
    const data = await exportMyData();
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = t("exportedFileName");
    link.click();
    URL.revokeObjectURL(url);
  }

  const prayerPercent = stats && stats.total_missed > 0
    ? Math.round(((stats.total_missed - stats.total_remaining) / stats.total_missed) * 100)
    : 0;

  const fastingPercent =
    fasting && fasting.fasting_missed_days > 0
      ? Math.round((fasting.fasting_completed_days / fasting.fasting_missed_days) * 100)
      : 0;

  return (
    <>
      <AppNav />
      <main className="mx-auto max-w-6xl space-y-5 px-3 py-6 sm:px-6">
        <h1 className="text-2xl font-semibold text-foreground">{t("title")}</h1>

        <div className="grid grid-cols-2 gap-3">
          {stats && (
            <Card className="flex flex-col items-center text-center max-sm:p-3">
              <ProgressRing percent={prayerPercent} label={`${prayerPercent}%`} sublabel={tNav("prayers")} />
              <div className="mt-3 flex flex-col gap-1 sm:flex-row sm:gap-4 text-xs text-muted">
                <span>
                  {stats.total_completed} {t("totalCompleted").toLowerCase()}
                </span>
                <span>
                  {stats.total_remaining} {t("totalRemaining").toLowerCase()}
                </span>
              </div>
            </Card>
          )}

          {fasting && (
            <Card className="flex flex-col items-center text-center max-sm:p-3">
              <ProgressRing percent={fastingPercent} label={`${fastingPercent}%`} sublabel={tNav("fasting")} />
              <div className="mt-3 flex flex-col gap-1 sm:flex-row sm:gap-4 text-xs text-muted">
                <span>
                  {fasting.fasting_completed_days} {t("totalCompleted").toLowerCase()}
                </span>
                <span>
                  {fasting.fasting_remaining_days} {t("totalRemaining").toLowerCase()}
                </span>
              </div>
            </Card>
          )}
        </div>

        {failed && <Button variant="secondary" onClick={() => location.reload()}>{common("errorGeneric")} {common("retry")}</Button>}
        {calendar && <ActivityCalendars {...calendar} refresh={refresh}
          onChange={fasting => setCalendar(previous => previous && { ...previous, fasting })} />}

        {stats && Object.keys(stats.prayers).length > 0 && (
          <Card>
            <h2 className="text-lg font-medium text-foreground">{t("byPrayerTitle")}</h2>
            <div className="mt-4 space-y-3">
              {Object.entries(stats.prayers).map(([code, counts]) => (
                <ProgressBarRow
                  key={code}
                  label={tPrayers(`names.${code}`)}
                  completed={counts.completed}
                  total={counts.total}
                />
              ))}
            </div>
          </Card>
        )}

        <Button variant="secondary" onClick={handleExport}>
          {t("exportButton")}
        </Button>
      </main>
    </>
  );
}
