"use client";

import { useRef, useState } from "react";
import { useTranslations } from "next-intl";

import {
  CalculationBreakdown, CountField, DateField, FemaleFields, isPrayerCount, ManualFields, readFemaleCalculation,
} from "./prayer-calculation-fields";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ApiRequestError } from "@/lib/api-client";
import {
  calculateFemaleComplex,
  calculateMaleSimple,
  calculateMissedDays,
  type FemaleResult,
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
  counts: Record<string, number>, current: PrayerItem[], individual?: PrayerType, manual = false,
): PreviewRow[] {
  const byType = new Map(current.map((prayer) => [prayer.prayer_type, prayer]));
  const types = individual ? [individual] : manual ? PRAYER_TYPES : regularPrayerTypes;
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
  onSaved: (savedSafar?: PrayerType) => Promise<void>;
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
  const c = useTranslations("calculation");
  const [mode, setMode] = useState<"manual" | "simple" | "detailed">("detailed");
  const manual = mode === "manual";
  const [breakdown, setBreakdown] = useState<FemaleResult | null>(null);
  const [calculation, setCalculation] = useState<PreviewRow[] | null>(null);
  const preview = individual
    ? (isPrayerCount(amount)
      ? calculationPreview({ [individual]: Number(amount) }, snapshot, individual) : null)
    : calculation;
  const completed = preview?.reduce((sum, row) => sum + row.completed, 0) ?? 0;
  const [error, setError] = useState<string | null>(null);
  const [calculating, setCalculating] = useState(false);
  const [saving, setSaving] = useState(false);
  const formRef = useRef<HTMLFormElement>(null);
  const calculationVersion = useRef(0);
  const reversedDates = mode === "detailed" && Boolean(maturityDate && prayerStartDate && maturityDate > prayerStartDate);

  function invalidateCalculation() {
    calculationVersion.current += 1;
    setReset(false);
    setCalculation(null);
    setBreakdown(null);
    setError(null);
    setCalculating(false);
  }

  async function handleCalculate(form: FormData) {
    invalidateCalculation();
    const version = calculationVersion.current;
    setCalculating(true);
    try {
      let request: Promise<{ counts: Record<string, number> }>;
      if (manual) {
        const entries = PRAYER_TYPES.filter((type) => form.has(type) && form.get(type) !== "")
          .map((type) => [type, Number(form.get(type))]);
        if (!entries.length) {
          setError(c("emptyManual"));
          return;
        }
        request = Promise.resolve({ counts: Object.fromEntries(entries) });
      } else if (mode === "simple") {
        request = calculateMissedDays(Number(form.get("days")));
      } else {
        request = isFemale
          ? calculateFemaleComplex(readFemaleCalculation(form, maturityDate, prayerStartDate))
          : calculateMaleSimple(maturityDate, prayerStartDate);
      }
      const [response, current] = await Promise.all([request, fetchPrayers()]);
      if (version === calculationVersion.current) {
        if ("period_days" in response) setBreakdown(response as FemaleResult);
        setCalculation(calculationPreview(response.counts, current, undefined, manual));
      }
    } catch (error) {
      if (version !== calculationVersion.current) return;
      if (error instanceof ApiRequestError && error.status === 422) {
        const code = error.detail === "resume" ? "resumeError" : error.detail;
        const keys = ["cycle", "hayd_total", "event_dates", "conception_range", "future_date", "overlap", "resumeError", "on_time", "nifas"];
        setError(c(typeof code === "string" && keys.includes(code) ? code : "invalid"));
      } else {
        setError(t("errors.generic"));
      }
    } finally {
      if (version === calculationVersion.current) setCalculating(false);
    }
  }

  async function handleSave() {
    if (!preview?.length) return;
    if (formRef.current && !formRef.current.reportValidity()) {
      invalidateCalculation();
      return;
    }
    const totals = Object.fromEntries(preview.map((row) => [row.type, row.next]));
    const expected = Object.fromEntries(preview.map((row) => [row.type, row.previous]));
    setError(null);
    setSaving(true);
    try {
      const resetFrom = reset && completed > 0
        ? Object.fromEntries(preview.map((row) => [row.type, row.completed]))
        : undefined;
      await savePrayerTotals(totals, expected, Boolean(individual) || manual, resetFrom);
      await onSaved(preview.find((row) => row.type.endsWith("_safar"))?.type);
    } catch (error) {
      if (error instanceof ApiRequestError && error.status === 409) {
        setCalculation(null);
        try {
          setReset(false);
          const current = await fetchPrayers();
          if (individual) setSnapshot(current);
          else setCalculation(calculationPreview(totals, current, undefined, manual));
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
            type="text"
            inputMode="numeric"
            pattern="[0-9]+"
            aria-invalid={!preview}
            value={amount}
            disabled={saving}
            onChange={(e) => {
              setAmount(e.target.value);
              invalidateCalculation();
            }}
            className="mt-1 min-w-0 w-full rounded-lg border border-border bg-surface-raised px-3 py-2 text-base text-foreground"
          />
          {amount && !preview && <span role="alert" className="text-red-400">{c("wholeNumber", { min: 0 })}</span>}
        </label>
      ) : (
        <>
          {isFemale && (
            <div className="mt-3 space-y-3">
              <p className="whitespace-pre-line text-sm leading-relaxed">{c("intro")}</p>
              <div className="grid grid-cols-3 gap-1 rounded-xl bg-surface-raised p-1">
                {(["manual", "simple", "detailed"] as const).map((option) => (
                  <button key={option} type="button" disabled={saving} aria-pressed={mode === option}
                    className="min-h-12 cursor-pointer rounded-lg px-1 py-2 text-xs text-muted aria-pressed:bg-primary-700 aria-pressed:text-white sm:text-sm"
                    onClick={() => {
                      if (mode !== option) {
                        invalidateCalculation();
                        setMode(option);
                      }
                    }}>
                    {c(option)}
                  </button>
                ))}
              </div>
            </div>
          )}
          <form ref={formRef} onInput={invalidateCalculation} onSubmit={(event) => {
            event.preventDefault();
            void handleCalculate(new FormData(event.currentTarget));
          }}>
            {/* Неактивные режимы хранят черновик, но не участвуют в проверке и FormData. */}
            {isFemale && (
              <>
                <fieldset hidden={!manual} disabled={saving || !manual} className="mt-4 min-w-0 space-y-3">
                  <ManualFields />
                </fieldset>
                <fieldset hidden={mode !== "simple"} disabled={saving || mode !== "simple"} className="mt-4 min-w-0 space-y-3">
                  <CountField name="days" label={c("days")} />
                  <p className="whitespace-pre-line text-sm text-muted">{c("daysHint")}</p>
                </fieldset>
              </>
            )}
            <fieldset hidden={mode !== "detailed"} disabled={saving || mode !== "detailed"} className="mt-4 min-w-0 space-y-3">
              <div className="grid min-w-0 gap-3 sm:grid-cols-2">
                <div className="min-w-0 space-y-2">
                  <DateField id="maturity-date" label={isFemale ? c("maturity") : t("maturityDateLabel")}
                    value={maturityDate} onValue={setMaturityDate} />
                  {isFemale && <p className="text-sm text-muted">{c("maturityHint")}</p>}
                </div>
                <div className="min-w-0 space-y-2">
                  <DateField id="prayer-start-date" label={t("prayerStartDateLabel")}
                    value={prayerStartDate} onValue={setPrayerStartDate} />
                  <p className="whitespace-pre-line text-sm text-muted">{c("rangeHint")}</p>
                </div>
              </div>
              {isFemale && <FemaleFields invalidate={invalidateCalculation} periodEnd={prayerStartDate} />}
            </fieldset>
            <Button type="submit" className="mt-4 w-full"
              disabled={(mode === "detailed" && (!maturityDate || !prayerStartDate || reversedDates)) || calculating || saving}>
              {t("calculateButton")}
            </Button>
          </form>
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
          {breakdown && <CalculationBreakdown result={breakdown} />}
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
          <h4 className="mt-4 text-sm font-medium">{t("remainingAfterSave")}</h4>
          <ul aria-live="polite" className="mt-2 space-y-2 text-sm">
            {preview.map((row) => (
              <li key={row.type}>
                <span className="flex flex-wrap justify-between gap-x-2 font-medium text-foreground">
                  <span>{t(`names.${row.type}`)}</span>
                  <strong className="break-all tabular-nums">{Math.max(0, row.next - (reset ? 0 : row.completed))}</strong>
                </span>
                {(row.previous > 0 || row.completed > 0) && (
                  <div className="text-muted">
                    {t("previewMissed", { previous: row.previous, total: row.next })}{" "}
                    {row.completed > 0 && t(reset ? "previewReset" : "previewCompleted", { count: row.completed })}
                  </div>
                )}
              </li>
            ))}
          </ul>
          {!individual && !manual && <p className="mt-3 text-sm text-muted">{t("safarUnchanged")}</p>}
          <Button className="mt-3 w-full" disabled={saving} onClick={handleSave}>
            {reset ? t("saveAndClear") : individual ? common("save") : t("saveButton")}
          </Button>
        </div>
      )}
    </Card>
  );
}
