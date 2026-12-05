"use client";

import { useFormatter, useTranslations } from "next-intl";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { fetchPeriodStatistics, type PeriodStatistics, type StatisticsPeriod } from "@/lib/moderator";

const presets = ["7", "30", "90"] as const;
const metrics = ["new_accounts", "prayer_users", "prayer_events", "completion_events"] as const;
const fieldClass = "w-full rounded-lg border border-border bg-surface-raised px-3 py-2 text-sm text-foreground";

type Result = { status: "loading" } | { status: "error" } | { status: "ready"; data: PeriodStatistics };

export function ModeratorPeriodStatistics() {
  const t = useTranslations("moderator.period");
  const common = useTranslations("common");
  const format = useFormatter();
  const [period, setPeriod] = useState<StatisticsPeriod>({ days: "30" });
  const [selection, setSelection] = useState<typeof presets[number] | "custom">("30");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [result, setResult] = useState<Result>({ status: "loading" });

  useEffect(() => {
    const request = new AbortController();
    fetchPeriodStatistics(period, request.signal)
      .then((data) => {
        if (!request.signal.aborted) setResult({ status: "ready", data });
      })
      .catch(() => {
        if (!request.signal.aborted) setResult({ status: "error" });
      });
    return () => request.abort();
  }, [period]);

  function apply(next: StatisticsPeriod) {
    setResult({ status: "loading" });
    setPeriod(next);
  }

  function formatDate(value: string) {
    return format.dateTime(new Date(`${value}T00:00:00Z`), { dateStyle: "medium", timeZone: "UTC" });
  }

  return (
    <Card>
      <h2 className="text-lg font-medium text-foreground">{t("title")}</h2>
      <label className="mt-3 block space-y-1 text-sm text-muted">
        <span>{t("select")}</span>
        <select
          className={fieldClass}
          value={selection}
          onChange={(event) => {
            const value = event.target.value;
            if (value === "custom") {
              setSelection(value);
              if (!start && result.status === "ready") {
                setStart(result.data.start_date);
                setEnd(result.data.end_date);
              }
            } else if (value === "7" || value === "30" || value === "90") {
              setSelection(value);
              apply({ days: value });
            }
          }}
        >
          {presets.map((days) => <option key={days} value={days}>{t("days", { days: Number(days) })}</option>)}
          <option value="custom">{t("custom")}</option>
        </select>
      </label>

      {selection === "custom" && (
        <form className="mt-3 grid gap-2 sm:grid-cols-2" onSubmit={(event) => {
          event.preventDefault();
          if (start && end && start <= end) apply({ start_date: start, end_date: end });
        }}>
          <label className="space-y-1 text-sm text-muted">
            <span>{t("start")}</span>
            <input type="date" className={fieldClass} value={start} onChange={(event) => setStart(event.target.value)} required />
          </label>
          <label className="space-y-1 text-sm text-muted">
            <span>{t("end")}</span>
            <input type="date" className={fieldClass} value={end} onChange={(event) => setEnd(event.target.value)} min={start || undefined} required />
          </label>
          <Button type="submit" variant="secondary" className="sm:col-span-2" disabled={!start || !end || start > end}>
            {t("apply")}
          </Button>
        </form>
      )}

      {result.status === "loading" && <p role="status" className="mt-4 text-sm text-muted">{common("loading")}</p>}
      {result.status === "error" && (
        <div className="mt-4 space-y-2">
          <p role="alert" className="text-sm text-red-400">{common("errorGeneric")}</p>
          <Button variant="secondary" type="button" onClick={() => apply({ ...period })}>{common("retry")}</Button>
        </div>
      )}
      {result.status === "ready" && (
        <div className="mt-4" aria-live="polite">
          <p className="text-sm text-muted">
            {t("range", { start: formatDate(result.data.start_date), end: formatDate(result.data.end_date) })}
          </p>
          <dl className="mt-3 grid gap-3 sm:grid-cols-2">
            {metrics.map((metric) => (
              <div className="rounded-lg border border-border px-3 py-2" key={metric}>
                <dt className="text-sm text-muted">{t(metric)}</dt>
                <dd className="text-xl font-semibold text-foreground">{format.number(result.data[metric])}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}
    </Card>
  );
}
