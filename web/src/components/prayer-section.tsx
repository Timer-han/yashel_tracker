"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";

import { PrayerCalculator } from "@/components/prayer-calculator";
import { ActivityHistory } from "@/components/activity-history";
import { PrayerTrackingGrid } from "@/components/prayer-tracking-grid";
import { fetchPrayers, type PrayerItem, type PrayerType } from "@/lib/prayers";

type Props = { gender: string | null; standalone?: boolean };

export function PrayerSection({ gender, standalone }: Props) {
  const t = useTranslations();
  const [prayers, setPrayers] = useState<PrayerItem[] | null>(null);
  const [editing, setEditing] = useState<"calculate" | PrayerType | null>(null);
  const [savedSafar, setSavedSafar] = useState<PrayerType>();
  const [failed, setFailed] = useState(false);
  const [dismissed, setDismissed] = useState(false);
  const [pending, setPending] = useState(false);
  const Heading = standalone ? "h1" : "h2";

  useEffect(() => {
    let active = true;
    fetchPrayers()
      .then((data) => { if (active) setPrayers(data); })
      .catch(() => { if (active) setFailed(true); });
    return () => { active = false; };
  }, []);

  async function reload() {
    setPending(true);
    try {
      setPrayers(await fetchPrayers());
      setFailed(false);
      setEditing(null);
    } catch {
      setFailed(true);
    } finally {
      setPending(false);
    }
  }

  return (
    <section aria-labelledby="prayers-heading" className="sm:space-y-1.5">
      <div className="flex min-h-10 flex-wrap items-center gap-x-2 sm:gap-x-4">
        <Heading id="prayers-heading" className="mr-auto text-xl font-semibold text-foreground">
          {t("prayers.title")}
        </Heading>
        <ActivityHistory section="prayers" />
        {prayers && (prayers.length > 0 || dismissed) && !editing && !failed && (
          <button
            className="min-h-11 cursor-pointer px-1 text-sm font-medium text-foreground underline decoration-primary-400/70 underline-offset-4 hover:decoration-current"
            disabled={pending}
            onClick={() => setEditing("calculate")}
          >
            {t(prayers.length > 0 ? "dashboard.recalculate" : "prayers.calculateButton")}
          </button>
        )}
      </div>
      {failed ? (
        <div role="alert">
          {t("prayers.errors.load")}
          <button className="ml-2 min-h-11 cursor-pointer underline" disabled={pending} onClick={reload}>
            {t("common.retry")}
          </button>
        </div>
      ) : !prayers ? (
        <p role="status" className="text-sm text-muted">{t("common.loading")}</p>
      ) : editing || (prayers.length === 0 && !dismissed) ? (
        <PrayerCalculator
          gender={gender}
          onSaved={async (safar) => {
            setSavedSafar(safar);
            await reload();
          }}
          onCancel={async () => {
            setSavedSafar(undefined);
            setDismissed(true);
            await reload();
          }}
          individual={editing && editing !== "calculate" ? editing : undefined}
          prayers={prayers}
        />
      ) : prayers.length === 0 ? null : (
        <PrayerTrackingGrid
          prayers={prayers}
          savedSafar={savedSafar}
          onEdit={setEditing}
          reload={reload}
          pending={pending}
          setPending={setPending}
        />
      )}
    </section>
  );
}
