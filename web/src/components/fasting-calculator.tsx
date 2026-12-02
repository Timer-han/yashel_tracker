"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { calculateFastingBetweenDates, calculateFastingByYears, updateFastingMissed } from "@/lib/fasting";

export function FastingCalculator({ onSaved }: { onSaved: () => void }) {
  const t = useTranslations("fasting");

  const [mode, setMode] = useState<"dates" | "years">("dates");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [years, setYears] = useState(1);
  const [resultDays, setResultDays] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  async function handleCalculate() {
    setError(null);
    setResultDays(null);
    try {
      const response =
        mode === "dates"
          ? await calculateFastingBetweenDates(startDate, endDate)
          : await calculateFastingByYears(years);
      setResultDays(response.fasting_days);
    } catch {
      setError(t("errors.generic"));
    }
  }

  async function applyResultAsMissed() {
    if (resultDays === null) return;
    setPending(true);
    try {
      await updateFastingMissed(resultDays);
      setResultDays(null);
      onSaved();
    } finally {
      setPending(false);
    }
  }

  return (
    <Card>
      <div className="flex gap-2">
        <Button
          variant={mode === "dates" ? "primary" : "secondary"}
          className="flex-1"
          onClick={() => setMode("dates")}
        >
          {t("betweenDatesTitle")}
        </Button>
        <Button
          variant={mode === "years" ? "primary" : "secondary"}
          className="flex-1"
          onClick={() => setMode("years")}
        >
          {t("byYearsTitle")}
        </Button>
      </div>

      {mode === "dates" ? (
        <div className="mt-4 space-y-3">
          <div>
            <label className="text-sm text-foreground">{t("startDateLabel")}</label>
            <input
              type="date"
              value={startDate}
              onChange={(event) => setStartDate(event.target.value)}
              className="mt-1 w-full rounded-lg border border-border bg-surface-raised px-3 py-2 text-foreground outline-none focus:border-primary-500"
            />
          </div>
          <div>
            <label className="text-sm text-foreground">{t("endDateLabel")}</label>
            <input
              type="date"
              value={endDate}
              onChange={(event) => setEndDate(event.target.value)}
              className="mt-1 w-full rounded-lg border border-border bg-surface-raised px-3 py-2 text-foreground outline-none focus:border-primary-500"
            />
          </div>
        </div>
      ) : (
        <div className="mt-4">
          <label className="text-sm text-foreground">{t("yearsLabel")}</label>
          <input
            type="number"
            min={1}
            value={years}
            onChange={(event) => setYears(Number(event.target.value))}
            className="mt-1 w-full rounded-lg border border-border bg-surface-raised px-3 py-2 text-foreground outline-none focus:border-primary-500"
          />
        </div>
      )}

      <Button
        className="mt-4 w-full"
        disabled={mode === "dates" ? !startDate || !endDate : years < 1}
        onClick={handleCalculate}
      >
        {t("calculateButton")}
      </Button>

      {error && <p className="mt-3 text-sm text-red-400">{error}</p>}

      {resultDays !== null && (
        <div className="mt-4 rounded-lg border border-primary-800 bg-primary-900/40 p-4">
          <p className="text-2xl font-semibold text-foreground">
            {resultDays} <span className="text-sm text-muted">{t("resultLabel")}</span>
          </p>
          <Button className="mt-3 w-full" disabled={pending} onClick={applyResultAsMissed}>
            {t("addMissed")}
          </Button>
        </div>
      )}
    </Card>
  );
}
