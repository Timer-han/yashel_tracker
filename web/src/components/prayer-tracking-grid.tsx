"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import {
  fetchPrayers,
  resetPrayers,
  updatePrayerCount,
  type PrayerItem,
} from "@/lib/prayers";

export function PrayerTrackingGrid({ refreshKey }: { refreshKey: number }) {
  const t = useTranslations("prayers");
  const [prayers, setPrayers] = useState<PrayerItem[] | null>(null);
  const [pending, setPending] = useState<string | null>(null);

  async function reload() {
    setPrayers(await fetchPrayers());
  }

  useEffect(() => {
    let ignore = false;
    fetchPrayers().then((data) => {
      if (!ignore) setPrayers(data);
    });
    return () => {
      ignore = true;
    };
  }, [refreshKey]);

  async function changeBy(prayerType: string, delta: number) {
    setPending(prayerType);
    try {
      await updatePrayerCount(prayerType, delta);
      await reload();
    } finally {
      setPending(null);
    }
  }

  async function handleReset() {
    if (!window.confirm(t("resetConfirm"))) return;
    await resetPrayers();
    await reload();
  }

  if (prayers === null) {
    return null;
  }

  if (prayers.length === 0) {
    return (
      <Card>
        <p className="text-sm text-muted">{t("noData")}</p>
      </Card>
    );
  }

  return (
    <Card>
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-medium text-foreground">{t("trackingTitle")}</h2>
        <button
          onClick={handleReset}
          className="text-xs text-muted hover:text-red-400 cursor-pointer"
        >
          {t("resetButton")}
        </button>
      </div>

      <div className="mt-4 space-y-2">
        {prayers
          .filter((p) => p.total_missed > 0)
          .map((prayer) => (
            <div
              key={prayer.prayer_type}
              className="flex items-center justify-between rounded-lg border border-border bg-surface-raised px-4 py-2.5"
            >
              <div>
                <p className="text-sm font-medium text-foreground">
                  {t(`names.${prayer.prayer_type}`)}
                </p>
                <p className="text-xs text-muted">
                  {t("totalMissed")}: {prayer.total_missed} · {t("completed")}: {prayer.completed} ·{" "}
                  {t("remaining")}: {prayer.remaining}
                </p>
              </div>
              <div className="flex gap-2">
                <Button
                  variant="secondary"
                  className="px-3 py-1.5"
                  disabled={pending === prayer.prayer_type || prayer.completed === 0}
                  onClick={() => changeBy(prayer.prayer_type, -1)}
                >
                  {t("removeOne")}
                </Button>
                <Button
                  className="px-3 py-1.5"
                  disabled={pending === prayer.prayer_type || prayer.remaining === 0}
                  onClick={() => changeBy(prayer.prayer_type, 1)}
                >
                  {t("addOne")}
                </Button>
              </div>
            </div>
          ))}
      </div>
    </Card>
  );
}
