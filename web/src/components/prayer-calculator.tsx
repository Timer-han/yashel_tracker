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
  savePrayerTotals,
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

function calculationPreview(
  counts: Record<string, number>, current: PrayerItem[], individual?: PrayerType,
): PreviewRow[] {
  const byType = new Map(current.map((prayer) => [prayer.prayer_type, prayer]));
  const types = individual ? [individual] : regularPrayerTypes;
  return types.filter((type) => Object.hasOwn(counts, type)).map((type) => ({
    type,
    previous: byType.get(type)?.total_missed ?? 0,
    next: counts[type],
    completed: byType.get(type)?.completed ?? 0,
  }));
}

export function PrayerCalculator({
  gender,
  onSaved,
  onCancel,
  individual,
  prayers,
}: {
  gender: string | null;
  onSaved: () => Promise<void>;
  onCancel?: () => Promise<void>;
  individual?: PrayerType;
  prayers: PrayerItem[];
}) {
  const t = useTranslations("prayers");
  const common = useTranslations("common");
  const [amount, setAmount] = useState(() =>
    String(prayers.find((p) => p.prayer_type === individual)?.total_missed ?? 0),
  );
  const [snapshot, setSnapshot] = useState(prayers);
  const [reset, setReset] = useState(false);
  const isFemale = gender === "female";

  const [maturityDate, setMaturityDate] = useState("");
  const [prayerStartDate, setPrayerStartDate] = useState("");
  const [regularCycle, setRegularCycle] = useState(true);
  const [averageHayd, setAverageHayd] = useState(5);
  const [calculation, setCalculation] = useState<PreviewRow[] | null>(null);
  const preview = individual
    ? (/^\d+$/.test(amount) && Number.isSafeInteger(Number(amount))
      ? calculationPreview({ [individual]: Number(amount) }, snapshot, individual) : null)
    : calculation;
  const completed = preview?.reduce((sum, row) => sum + row.completed, 0) ?? 0;
  const [error, setError] = useState<string | null>(null);
  const [calculating, setCalculating] = useState(false);
  const [saving, setSaving] = useState(false);
  const calculationVersion = useRef(0);
  const reversedDates = Boolean(maturityDate && prayerStartDate && maturityDate > prayerStartDate);

  function invalidateCalculation() {
    calculationVersion.current += 1;
    setReset(false);
    setCalculation(null);
    setError(null);
    setCalculating(false);
  }

  async function handleCalculate() {
    const version = ++calculationVersion.current;
    setReset(false);
    setError(null);
    setCalculation(null);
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
        setCalculation(calculationPreview(response.counts, current));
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
      const resetFrom = reset && completed > 0
        ? Object.fromEntries(preview.map((row) => [row.type, row.completed]))
        : undefined;
      await savePrayerTotals(totals, expected, Boolean(individual), resetFrom);
      await onSaved();
    } catch (error) {
      if (error instanceof ApiRequestError && error.status === 409) {
        setCalculation(null);
        try {
          setReset(false);
          const current = await fetchPrayers();
          if (individual) setSnapshot(current);
          else setCalculation(calculationPreview(totals, current));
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
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-lg font-medium text-foreground">
          {individual ? t(`names.${individual}`) : t("calculateTitle")}
        </h2>
        {onCancel && (
          <button onClick={onCancel} disabled={saving} className="min-h-11 cursor-pointer text-sm text-muted hover:underline">
            {common("cancel")}
          </button>
        )}
      </div>
      {individual ? (
        <label className="mt-3 block text-sm text-muted">
          {t("editTotal")}
          <input
            type="number"
            inputMode="numeric"
            min={0}
            step={1}
            value={amount}
            disabled={saving}
            onChange={(e) => {
              setAmount(e.target.value);
              invalidateCalculation();
            }}
            className="mt-1 min-w-0 w-full rounded-lg border border-border bg-surface-raised px-3 py-2 text-base text-foreground"
          />
        </label>
      ) : (
        <>
          <fieldset disabled={saving} className="mt-4 min-w-0 space-y-3">
            <div>
              <label htmlFor="maturity-date" className="text-sm text-foreground">{t("maturityDateLabel")}</label>
              <input
                id="maturity-date"
                type="date"
                value={maturityDate}
                onChange={(event) => {
                  setMaturityDate(event.target.value);
                  invalidateCalculation();
                }}
                className="mt-1 min-w-0 w-full rounded-lg border border-border bg-surface-raised px-3 py-2 text-foreground outline-none focus:border-primary-500"
              />
            </div>
            <div>
              <label htmlFor="prayer-start-date" className="text-sm text-foreground">{t("prayerStartDateLabel")}</label>
              <input
                id="prayer-start-date"
                type="date"
                value={prayerStartDate}
                onChange={(event) => {
                  setPrayerStartDate(event.target.value);
                  invalidateCalculation();
                }}
                className="mt-1 min-w-0 w-full rounded-lg border border-border bg-surface-raised px-3 py-2 text-foreground outline-none focus:border-primary-500"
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
                  <label htmlFor="average-hayd" className="text-sm text-foreground">{t("averageHaydLabel")}</label>
                  <input
                    id="average-hayd"
                    type="number"
                    min={3}
                    max={10}
                    value={averageHayd}
                    onChange={(event) => {
                      setAverageHayd(Number(event.target.value));
                      invalidateCalculation();
                    }}
                    className="mt-1 min-w-0 w-full rounded-lg border border-border bg-surface-raised px-3 py-2 text-foreground outline-none focus:border-primary-500"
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
        </>
      )}

      {(reversedDates || error) && (
        <p role="alert" className="mt-3 text-sm text-red-400">
          {reversedDates ? t("errors.dateOrder") : error}
        </p>
      )}

      {!!preview?.length && (
        <div className="mt-4 rounded-lg border border-border bg-surface-raised p-4">
          <h3 className="text-sm font-medium">{t("resultTitle")}</h3>
          {completed > 0 && (
            <fieldset disabled={saving} className="mt-3 text-sm">
              <legend>{t("progressChoice", { count: completed })}</legend>
              <label className="flex min-h-10 cursor-pointer items-center gap-2">
                <input type="radio" name="progress" checked={!reset} onChange={() => setReset(false)} />
                {t("keepProgress")}
              </label>
              <label className="flex min-h-10 cursor-pointer items-center gap-2">
                <input type="radio" name="progress" checked={reset} onChange={() => setReset(true)} />
                {t("clearProgress")}
              </label>
            </fieldset>
          )}
          <ul aria-live="polite" className="mt-2 space-y-2 text-sm">
            {preview.map((row) => (
              <li key={row.type}>
                <span className="font-medium text-foreground">{t(`names.${row.type}`)}</span>
                <div className="text-muted">
                  {t("totalMissed")}: {row.previous} → {row.next} · {t("completed")}: {row.completed}{reset && row.completed > 0 && " → 0"} ·{" "}
                  {t("remainingAfterSave")}: {Math.max(0, row.next - (reset ? 0 : row.completed))}
                </div>
              </li>
            ))}
          </ul>
          {!individual && <p className="mt-3 text-sm text-muted">{t("safarUnchanged")}</p>}
          <Button className="mt-3 w-full" disabled={saving} onClick={handleSave}>
            {reset ? t("saveAndClear") : individual ? common("save") : t("saveButton")}
          </Button>
        </div>
      )}
    </Card>
  );
}
