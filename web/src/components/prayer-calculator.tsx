"use client";

import { useRef, useState } from "react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ApiRequestError } from "@/lib/api-client";
import {
  calculateFemaleComplex,
  calculateMaleSimple,
  fetchPrayers,
  PRAYER_TYPES,
  setPrayers,
  type PrayerItem,
  type PrayerType,
} from "@/lib/prayers";

const regularPrayerTypes = PRAYER_TYPES.filter((type) => !type.endsWith("_safar"));

type PreviewRow = {
  type: PrayerType;
  previous: number;
  next: number;
  completed: number;
};

function calculationPreview(counts: Record<string, number>, current: PrayerItem[]): PreviewRow[] {
  const byType = new Map(current.map((prayer) => [prayer.prayer_type, prayer]));
  return regularPrayerTypes.filter((type) => Object.hasOwn(counts, type)).map((type) => ({
    type,
    previous: byType.get(type)?.total_missed ?? 0,
    next: counts[type],
    completed: byType.get(type)?.completed ?? 0,
  }));
}

export function PrayerCalculator({
  gender,
  onSaved,
}: {
  gender: string | null;
  onSaved: () => void;
}) {
  const t = useTranslations("prayers");
  const isFemale = gender === "female";

  const [maturityDate, setMaturityDate] = useState("");
  const [prayerStartDate, setPrayerStartDate] = useState("");
  const [regularCycle, setRegularCycle] = useState(true);
  const [averageHayd, setAverageHayd] = useState(5);
  const [preview, setPreview] = useState<PreviewRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [calculating, setCalculating] = useState(false);
  const [saving, setSaving] = useState(false);
  const calculationVersion = useRef(0);
  const reversedDates = Boolean(maturityDate && prayerStartDate && maturityDate > prayerStartDate);

  function invalidateCalculation() {
    calculationVersion.current += 1;
    setPreview(null);
    setError(null);
    setCalculating(false);
  }

  async function handleCalculate() {
    const version = ++calculationVersion.current;
    setError(null);
    setPreview(null);
    setCalculating(true);
    try {
      const [response, current] = await Promise.all([
        isFemale
          ? calculateFemaleComplex({
            maturity_date: maturityDate,
            prayer_start_date: prayerStartDate,
            regular_cycle: regularCycle,
            hayd_data: { use_total: false, average_hayd: averageHayd },
          })
          : calculateMaleSimple(maturityDate, prayerStartDate),
        fetchPrayers(),
      ]);
      if (version === calculationVersion.current) {
        setPreview(calculationPreview(response.counts, current));
      }
    } catch {
      if (version === calculationVersion.current) setError(t("errors.generic"));
    } finally {
      if (version === calculationVersion.current) setCalculating(false);
    }
  }

  async function handleSave() {
    if (!preview?.length) return;
    const totals = Object.fromEntries(preview.map((row) => [row.type, row.next]));
    const expected = Object.fromEntries(preview.map((row) => [row.type, row.previous]));
    setError(null);
    setSaving(true);
    try {
      await setPrayers(totals, expected);
      setPreview(null);
      onSaved();
    } catch (error) {
      if (error instanceof ApiRequestError && error.status === 409) {
        setPreview(null);
        try {
          setPreview(calculationPreview(totals, await fetchPrayers()));
          setError(t("errors.totalsChanged"));
        } catch {
          setError(t("errors.generic"));
        }
      } else {
        setError(t("errors.save"));
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card>
      <h2 className="text-lg font-medium text-foreground">{t("calculateTitle")}</h2>

      <fieldset disabled={saving} className="mt-4 space-y-3">
        <div>
          <label className="text-sm text-foreground">{t("maturityDateLabel")}</label>
          <input
            type="date"
            value={maturityDate}
            onChange={(event) => {
              setMaturityDate(event.target.value);
              invalidateCalculation();
            }}
            className="mt-1 w-full rounded-lg border border-border bg-surface-raised px-3 py-2 text-foreground outline-none focus:border-primary-500"
          />
        </div>
        <div>
          <label className="text-sm text-foreground">{t("prayerStartDateLabel")}</label>
          <input
            type="date"
            value={prayerStartDate}
            onChange={(event) => {
              setPrayerStartDate(event.target.value);
              invalidateCalculation();
            }}
            className="mt-1 w-full rounded-lg border border-border bg-surface-raised px-3 py-2 text-foreground outline-none focus:border-primary-500"
          />
        </div>

        {isFemale && (
          <>
            <div className="flex items-center gap-2">
              <input
                id="regular-cycle"
                type="checkbox"
                checked={regularCycle}
                onChange={(event) => {
                  setRegularCycle(event.target.checked);
                  invalidateCalculation();
                }}
              />
              <label htmlFor="regular-cycle" className="text-sm text-foreground">
                {t("regularCycleLabel")}
              </label>
            </div>
            <div>
              <label className="text-sm text-foreground">{t("averageHaydLabel")}</label>
              <input
                type="number"
                min={3}
                max={10}
                value={averageHayd}
                onChange={(event) => {
                  setAverageHayd(Number(event.target.value));
                  invalidateCalculation();
                }}
                className="mt-1 w-full rounded-lg border border-border bg-surface-raised px-3 py-2 text-foreground outline-none focus:border-primary-500"
              />
            </div>
          </>
        )}
      </fieldset>

      <Button
        className="mt-4 w-full"
        disabled={!maturityDate || !prayerStartDate || reversedDates || calculating || saving}
        onClick={handleCalculate}
      >
        {t("calculateButton")}
      </Button>

      {(reversedDates || error) && (
        <p role="alert" className="mt-3 text-sm text-red-400">
          {reversedDates ? t("errors.dateOrder") : error}
        </p>
      )}

      {!!preview?.length && (
        <div className="mt-4 rounded-lg border border-primary-800 bg-primary-900/40 p-4">
          <h3 className="text-sm font-medium text-primary-300">{t("resultTitle")}</h3>
          <ul className="mt-2 space-y-2 text-sm">
            {preview.map((row) => (
              <li key={row.type}>
                <span className="font-medium text-foreground">{t(`names.${row.type}`)}</span>
                <div className="text-muted">
                  {t("totalMissed")}: {row.previous} → {row.next} · {t("completed")}: {row.completed} ·{" "}
                  {t("remainingAfterSave")}: {Math.max(0, row.next - row.completed)}
                </div>
              </li>
            ))}
          </ul>
          <p className="mt-3 text-sm text-muted">{t("safarUnchanged")}</p>
          <Button className="mt-3 w-full" disabled={saving} onClick={handleSave}>
            {t("saveButton")}
          </Button>
        </div>
      )}
    </Card>
  );
}
