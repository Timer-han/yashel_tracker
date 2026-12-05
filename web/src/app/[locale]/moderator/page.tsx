"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";

import { AccountLoadError } from "@/components/account-load-error";
import { AppNav } from "@/components/app-nav";
import { ModeratorPeriodStatistics } from "@/components/moderator-period-statistics";
import { Card } from "@/components/ui/card";
import { Link } from "@/i18n/navigation";
import { fetchGlobalStatistics, type GlobalStatistics } from "@/lib/moderator";
import { useCurrentUser } from "@/lib/use-current-user";

function topEntries(record: Record<string, number>, limit = 8) {
  return Object.entries(record)
    .sort((a, b) => b[1] - a[1])
    .slice(0, limit);
}

export default function ModeratorPage() {
  const t = useTranslations("moderator");
  const state = useCurrentUser();
  const [stats, setStats] = useState<GlobalStatistics | null>(null);

  const authorized =
    state.status === "authenticated" && (state.user.role === "moderator" || state.user.role === "admin");

  useEffect(() => {
    if (!authorized) return;
    let ignore = false;
    fetchGlobalStatistics().then((data) => {
      if (!ignore) setStats(data);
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

  return (
    <>
      <AppNav />
      <main className="mx-auto max-w-2xl space-y-6 px-6 py-12">
        <div className="flex items-center justify-between">
          <h1 className="text-2xl font-semibold text-foreground">{t("title")}</h1>
          <Link
            href="/moderator/broadcast"
            className="rounded-lg bg-primary-500 px-4 py-2 text-sm font-medium text-primary-900 hover:bg-primary-400"
          >
            {t("broadcastLink")}
          </Link>
        </div>

        <ModeratorPeriodStatistics />

        {stats && (
          <>
            <h2 className="text-lg font-medium text-foreground">{t("allTime")}</h2>
            <Card>
              <p className="text-2xl font-semibold text-foreground">
                {stats.user_statistics.total_registered}
              </p>
              <p className="text-xs text-muted">{t("totalRegistered")}</p>
            </Card>

            <Card>
              <h2 className="text-lg font-medium text-foreground">{t("byGender")}</h2>
              <div className="mt-3 space-y-1 text-sm">
                {topEntries(stats.user_statistics.by_gender).map(([key, count]) => (
                  <div key={key} className="flex justify-between text-muted">
                    <span>{key}</span>
                    <span>{count}</span>
                  </div>
                ))}
              </div>
            </Card>

            <Card>
              <h2 className="text-lg font-medium text-foreground">{t("byCity")}</h2>
              <div className="mt-3 space-y-1 text-sm">
                {topEntries(stats.user_statistics.by_city).map(([key, count]) => (
                  <div key={key} className="flex justify-between text-muted">
                    <span>{key}</span>
                    <span>{count}</span>
                  </div>
                ))}
              </div>
            </Card>

            <Card>
              <h2 className="text-lg font-medium text-foreground">{t("byAgeGroup")}</h2>
              <div className="mt-3 space-y-1 text-sm">
                {topEntries(stats.user_statistics.by_age_group).map(([key, count]) => (
                  <div key={key} className="flex justify-between text-muted">
                    <span>{key}</span>
                    <span>{count}</span>
                  </div>
                ))}
              </div>
            </Card>
          </>
        )}
      </main>
    </>
  );
}
