"use client";

import { useRef, useState } from "react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ApiRequestError } from "@/lib/api-client";
import {
  calculateFastingBetweenDates, calculateFastingByYears, fetchFastingStatus, saveFastingTotal, type FastingStatus,
} from "@/lib/fasting";

export function FastingCalculator({ onSaved }: { onSaved: () => void }) {
  const t = useTranslations("fasting");

  const [mode, setMode] = useState<"dates" | "years">("dates");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [years, setYears] = useState(1);
  const [preview, setPreview] = useState<{ days: number; previous: FastingStatus } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const version = useRef(0);
  const completed = preview?.previous.fasting_completed_days ?? 0;

  function invalidate() {
    version.current++;
    setPreview(null);
    setError(null);
  }

  async function handleCalculate() {
    invalidate();
    const current = version.current;
    try {
      const [result, previous] = await Promise.all([
        mode === "dates" ? calculateFastingBetweenDates(startDate, endDate) : calculateFastingByYears(years),
        fetchFastingStatus(),
      ]);
      if (current === version.current) setPreview({ days: result.fasting_days, previous });
    } catch {
      if (current === version.current) setError(t("errors.generic"));
    }
  }

  async function save(reset: boolean) {
    if (!preview || pending) return;
    setPending(true);
    try {
      await saveFastingTotal(preview.days, preview.previous, reset);
      invalidate();
      onSaved();
    } catch (error) {
      invalidate();
      setError(t(error instanceof ApiRequestError && error.status === 409 ? "errors.changed" : "errors.save"));
    } finally {
      setPending(false);
    }
  }

  return (
    <Card>
      <fieldset disabled={pending} onInput={invalidate} className="min-w-0">
        <div className="flex gap-2">
          <Button
            variant={mode === "dates" ? "primary" : "secondary"}
            className="flex-1"
            onClick={() => { invalidate(); setMode("dates"); }}
          >
            {t("betweenDatesTitle")}
          </Button>
          <Button
            variant={mode === "years" ? "primary" : "secondary"}
            className="flex-1"
            onClick={() => { invalidate(); setMode("years"); }}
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
          disabled={mode === "dates" ? !startDate || !endDate || startDate >= endDate : !Number.isSafeInteger(years) || years < 1}
          onClick={handleCalculate}
        >
          {t("calculateButton")}
        </Button>

        {error && <p role="alert" className="mt-3 text-sm text-red-400">{error}</p>}
        {preview && (
          <div className="mt-4 space-y-3 rounded-lg border border-border bg-surface-raised p-4">
            <p className="font-semibold">{t("preview", { old: preview.previous.fasting_missed_days, new: preview.days })}</p>
            {completed > 0 && <p className="text-sm">{t("replace", { count: completed })}</p>}
            {completed <= preview.days && (
              <>
                <p>{t("left", { count: preview.days - completed })}</p>
                <Button className="w-full" onClick={() => save(false)}>
                  {t(completed ? "keepProgress" : "save")}
                </Button>
              </>
            )}
            {completed > 0 && (
              <Button className="w-full" variant="secondary" onClick={() => save(true)}>
                {t("clearProgress")}
              </Button>
            )}
          </div>
        )}
      </fieldset>
    </Card>
  );
}
