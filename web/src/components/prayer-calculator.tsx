"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { calculateFemaleComplex, calculateMaleSimple, setPrayers } from "@/lib/prayers";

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
  const [result, setResult] = useState<Record<string, number> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function handleCalculate() {
    setError(null);
    setResult(null);
    try {
      const response = isFemale
        ? await calculateFemaleComplex({
            maturity_date: maturityDate,
            prayer_start_date: prayerStartDate,
            regular_cycle: regularCycle,
            hayd_data: { use_total: false, average_hayd: averageHayd },
          })
        : await calculateMaleSimple(maturityDate, prayerStartDate);
      setResult(response.counts);
    } catch {
      setError(t("errors.generic"));
    }
  }

  async function handleSave() {
    if (!result) return;
    setSaving(true);
    try {
      await setPrayers(result);
      setResult(null);
      onSaved();
    } finally {
      setSaving(false);
    }
  }

  const total = result ? Object.values(result).reduce((sum, n) => sum + n, 0) : 0;

  return (
    <Card>
      <h2 className="text-lg font-medium text-foreground">{t("calculateTitle")}</h2>

      <div className="mt-4 space-y-3">
        <div>
          <label className="text-sm text-foreground">{t("maturityDateLabel")}</label>
          <input
            type="date"
            value={maturityDate}
            onChange={(event) => setMaturityDate(event.target.value)}
            className="mt-1 w-full rounded-lg border border-border bg-surface-raised px-3 py-2 text-foreground outline-none focus:border-primary-500"
          />
        </div>
        <div>
          <label className="text-sm text-foreground">{t("prayerStartDateLabel")}</label>
          <input
            type="date"
            value={prayerStartDate}
            onChange={(event) => setPrayerStartDate(event.target.value)}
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
                onChange={(event) => setRegularCycle(event.target.checked)}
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
                onChange={(event) => setAverageHayd(Number(event.target.value))}
                className="mt-1 w-full rounded-lg border border-border bg-surface-raised px-3 py-2 text-foreground outline-none focus:border-primary-500"
              />
            </div>
          </>
        )}
      </div>

      <Button
        className="mt-4 w-full"
        disabled={!maturityDate || !prayerStartDate}
        onClick={handleCalculate}
      >
        {t("calculateButton")}
      </Button>

      {error && <p className="mt-3 text-sm text-red-400">{error}</p>}

      {result && (
        <div className="mt-4 rounded-lg border border-primary-800 bg-primary-900/40 p-4">
          <h3 className="text-sm font-medium text-primary-300">{t("resultTitle")}</h3>
          <p className="mt-1 text-2xl font-semibold text-foreground">
            {total} <span className="text-sm text-muted">{t("totalLabel")}</span>
          </p>
          <Button className="mt-3 w-full" disabled={saving} onClick={handleSave}>
            {t("saveButton")}
          </Button>
        </div>
      )}
    </Card>
  );
}
