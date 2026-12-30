"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { PRAYER_TYPES, type FemaleCalculation, type FemaleResult } from "@/lib/prayers";

const input = "mt-1 block min-h-11 w-full min-w-0 rounded-lg border border-border bg-surface-raised px-3 py-2 text-base text-foreground";
const field = "block min-w-0 text-sm text-muted";
const pair = "grid grid-cols-1 gap-3 sm:grid-cols-2";
const methods = ["regular", "irregular", "sample", "known"] as const;

function parseDecimal(value: string) {
  return Number(value.replace(",", "."));
}

export function isPrayerCount(value: string) {
  return /^[0-9]+$/.test(value) && Number.isSafeInteger(Number(value));
}

export function CountField({ name, label, min = 0, max = Number.MAX_SAFE_INTEGER, optional, decimal, onValue }: {
  name: string; label: string; min?: number; max?: number; optional?: boolean; decimal?: boolean;
  onValue?: (value: string) => void;
}) {
  const c = useTranslations("calculation");
  return (
    <label className={field}>
      {label}
      {decimal ? (
        <input type="text" name={name} required={!optional} inputMode="decimal" pattern="[0-9]+([.,][0-9]+)?"
          className={input} onChange={(event) => {
            const field = event.currentTarget;
            const n = parseDecimal(field.value);
            const valid = !field.value || (Number.isFinite(n) && n >= min && n <= max);
            field.setCustomValidity(valid ? "" : c("cycle"));
          }} />
      ) : (
        <input type="text" name={name} required={!optional} inputMode="numeric" pattern="[0-9]+"
          className={input} onChange={(e) => {
            const field = e.currentTarget;
            const value = field.value;
            const valid = !value || (isPrayerCount(value) && Number(value) >= min && Number(value) <= max);
            field.setCustomValidity(valid ? "" : max === Number.MAX_SAFE_INTEGER
              ? c("wholeNumber", { min }) : c("wholeRange", { min, max }));
            onValue?.(valid ? value : "");
          }} />
      )}
    </label>
  );
}

const calendarDay = /^\d{4}-\d{2}-\d{2}$/;

export function DateField({ id, name, label, optional, min, max, value, onValue }: {
  id?: string; name?: string; label: string; optional?: boolean; min?: string; max?: string; value?: string;
  onValue?: (value: string) => void;
}) {
  const c = useTranslations("calculation");
  const [invalidYear, setInvalidYear] = useState(false);
  return (
    <label className={field}>
      {label}
      <input type="date" id={id} name={name} required={!optional} min={min || "0001-01-01"}
        max={max || "9999-12-31"} value={value} className={input}
        onChange={(e) => {
          const day = e.currentTarget.value;
          const invalid = Boolean(day && !calendarDay.test(day));
          e.currentTarget.setCustomValidity(invalid ? c("invalidYear") : "");
          setInvalidYear(invalid);
          onValue?.(day);
        }} />
      {invalidYear && <span role="alert" className="text-red-400">{c("invalidYear")}</span>}
    </label>
  );
}

// Добавляем календарные дни без зависимости от часового пояса браузера.
function shiftDay(day: string, offset: number) {
  if (!calendarDay.test(day)) return "";
  const date = new Date(day + "T00:00:00Z");
  date.setUTCDate(date.getUTCDate() + offset);
  if (!Number.isFinite(date.getTime()) || date.getUTCFullYear() < 1 || date.getUTCFullYear() > 9999) return "";
  return date.toISOString().slice(0, 10);
}

export function ManualFields() {
  const t = useTranslations("prayers");
  const c = useTranslations("calculation");
  return (
    <>
      <p className="text-sm text-muted">{c("manualHint")}</p>
      <div className="grid grid-cols-2 gap-3">
        {PRAYER_TYPES.map((type) => <CountField key={type} name={type} label={t(`names.${type}`)} optional />)}
      </div>
    </>
  );
}

function CycleAfterEvent({ prefix, earliest, periodEnd }: {
  prefix: string; earliest: string; periodEnd: string;
}) {
  const c = useTranslations("calculation");
  const [resume, setResume] = useState({ day: "", noReturn: false, requireDate: false });
  // Конец периода вместо даты возвращения означает «ещё не вернулся».
  // При переносе границы прежнюю дату нельзя считать началом цикла.
  if (resume.noReturn && resume.day !== periodEnd) {
    return (
      <fieldset>
        <legend className="text-sm font-medium">{c("reviewResume")}</legend>
        {(["stillAbsent", "afterPause", "noPause"] as const).map((choice) => (
          <label key={choice} className="flex min-h-10 items-center gap-2 text-sm">
            <input type="radio" name={prefix + "returnStatus"} value={choice} required
              onChange={() => setResume({
                day: choice === "stillAbsent" ? periodEnd : "",
                noReturn: choice === "stillAbsent",
                requireDate: choice === "afterPause",
              })} />
            {c(choice)}
          </label>
        ))}
      </fieldset>
    );
  }
  const noReturn = resume.day === periodEnd;
  return (
    <>
      <DateField label={c("resume")} name={prefix + "resume"} optional={!resume.requireDate}
        min={earliest} max={periodEnd} value={resume.day} onValue={(day) => setResume({
          day, noReturn: Boolean(day && day === periodEnd), requireDate: false,
        })} />
      <p className="text-sm text-muted">{c("resumeHint", { end: periodEnd.split("-").reverse().join(".") })}</p>
      <fieldset hidden={noReturn} disabled={noReturn} className="min-w-0 space-y-3">
        <p className="text-sm">{c("changeCycle")}</p>
        <p className="text-sm text-muted">{c("afterHint")}</p>
        <div className={pair}>
          <CountField label={c("avg")} name={prefix + "hayd"} min={3} max={10} decimal optional />
          <CountField label={c("avgLength")} name={prefix + "length"} min={18} decimal optional />
        </div>
      </fieldset>
    </>
  );
}

function PregnancyFields({ prefix, kind, known, periodEnd }: {
  prefix: string; kind: "birth" | "miscarriage"; known: boolean; periodEnd: string;
}) {
  const c = useTranslations("calculation");
  const [eventDate, setEventDate] = useState("");
  const [nifas, setNifas] = useState("");
  const days = Number(nifas);
  const nifasEnd = eventDate && nifas && Number.isInteger(days) && days >= 0 && days <= 40
    ? shiftDay(eventDate, days) : "";
  const canResume = Boolean(nifasEnd && calendarDay.test(periodEnd) && nifasEnd < periodEnd);
  return (
    <>
      <input type="hidden" name="event" value={prefix} />
      <input type="hidden" name={prefix + "kind"} value={kind} />
      <div className={pair}>
        <DateField label={c("conception")} name={prefix + "begin"}
          max={periodEnd ? shiftDay(periodEnd, -1) : undefined} />
        <DateField label={c(kind === "birth" ? "birthDate" : "lossDate")} name={prefix + "end"} onValue={setEventDate} />
      </div>
      <CountField label={c("nifas")} name={prefix + "nifas"} max={40} onValue={setNifas} />
      <p className="text-sm text-muted">{c("nifasHint")}</p>
      {/* Пока даты редактируются, не теряем ввод и не отправляем скрытые поля. */}
      <fieldset hidden={known || !canResume} disabled={known || !canResume} className="min-w-0 space-y-3">
        <CycleAfterEvent prefix={prefix} earliest={nifasEnd} periodEnd={periodEnd} />
      </fieldset>
    </>
  );
}

function EventFields({ id, kind, known, periodEnd, remove }: {
  id: number; kind: "birth" | "miscarriage"; known: boolean; periodEnd: string; remove: () => void;
}) {
  const c = useTranslations("calculation");
  const prefix = `event-${id}-`;
  const [formed, setFormed] = useState("");
  return (
    <fieldset className="min-w-0 space-y-3 rounded-xl border border-border p-3">
      <legend className="px-1 font-medium">{c(kind)}</legend>
      {kind === "miscarriage" && (
        <fieldset>
          <legend className="text-sm font-medium">{c("formed")}</legend>
          {(["yes", "uncertain"] as const).map((value) => (
            <label key={value} className="flex min-h-10 items-center gap-2 text-sm">
              <input type="radio" name={prefix + "formed"} value={value} checked={formed === value}
                required onChange={() => setFormed(value)} />
              {c(value)}
            </label>
          ))}
          {formed === "uncertain" && <p role="status" className="text-sm">{c("uncertainHint")}</p>}
        </fieldset>
      )}
      {(kind === "birth" || formed === "yes") &&
        <PregnancyFields prefix={prefix} kind={kind} known={known} periodEnd={periodEnd} />}
      <button type="button" className="min-h-10 text-sm text-red-400 underline" onClick={remove}>{c("remove")}</button>
    </fieldset>
  );
}

export function FemaleFields({ invalidate, periodEnd }: { invalidate: () => void; periodEnd: string }) {
  const c = useTranslations("calculation");
  const t = useTranslations("prayers");
  const [source, setSource] = useState("regular");
  const [unknown, setUnknown] = useState(false);
  const [events, setEvents] = useState<{ id: number; kind: "birth" | "miscarriage" }[]>([]);
  const [showOnTime, setShowOnTime] = useState(false);
  const [showMenopause, setShowMenopause] = useState(false);
  const add = (kind: "birth" | "miscarriage") => {
    invalidate();
    setEvents((prev) => [...prev, { id: (prev.at(-1)?.id ?? 0) + 1, kind }]);
  };
  return (
    <>
      <p className="text-sm text-muted">{c("periodHint")}</p>
      <fieldset>
        <legend className="text-sm font-medium">{c("source")}</legend>
        {methods.map((method) => (
          <label key={method} className="flex min-h-10 items-center gap-2 text-sm">
            <input type="radio" name="source" value={method} checked={source === method} onChange={() => {
              setSource(method);
              setUnknown(false);
            }} />
            {c(method)}
          </label>
        ))}
      </fieldset>
      {source === "known" ? <CountField name="total" label={c("total")} /> : source === "sample" ? (
        <div className="space-y-3">
          <CountField name="cycles" label={c("sampleCount")} min={1} />
          <CountField name="sampleHayd" label={c("sampleHayd")} min={3} />
          <CountField name="sampleDays" label={c("sampleDays")} min={18} />
          <p className="text-sm text-muted">{c("sampleHint")}</p>
        </div>
      ) : (
        <>
          <div className={pair}>
            <CountField name="hayd" label={c(source === "regular" ? "hayd" : "avg")} min={3} max={10} decimal />
            {!unknown && <CountField name="length" label={c(source === "regular" ? "length" : "avgLength")} min={18} decimal />}
          </div>
          <p className="text-sm text-muted">{c("lengthHint")}</p>
          {source === "irregular" && <p className="text-sm text-muted">{c("averageHint")}</p>}
          <label className="flex min-h-10 items-center gap-2 text-sm">
            <input type="checkbox" checked={unknown} onChange={(e) => setUnknown(e.target.checked)} />
            {c("fallback")}
          </label>
        </>
      )}
      <h3 className="border-t border-border pt-4 font-medium">{c("events")}</h3>
      <p className="text-sm">{c("eventsNext")}</p>
      <p className="text-sm text-muted">{c("eventsHint")}</p>
      {events.map((event) => (
        <EventFields key={event.id} {...event} known={source === "known"} periodEnd={periodEnd} remove={() => {
          invalidate();
          setEvents((prev) => prev.filter((item) => item.id !== event.id));
        }} />
      ))}
      <div className="flex flex-wrap gap-2">
        {(["birth", "miscarriage"] as const).map((kind) => (
          <button type="button" key={kind} className="min-h-11 rounded-lg border border-border px-3 text-sm" onClick={() => add(kind)}>
            + {c(kind)}
          </button>
        ))}
      </div>
      <label className="flex min-h-9 items-center gap-2 text-sm">
        <input type="checkbox" checked={showMenopause} onChange={(e) => setShowMenopause(e.target.checked)} />
        {c("menopause")}
      </label>
      {showMenopause && <DateField name="menopause" label={c("menopauseDate")} />}
      <label className="flex min-h-9 items-center gap-2 text-sm">
        <input type="checkbox" checked={showOnTime} onChange={(e) => setShowOnTime(e.target.checked)} />
        {c("onTime")}
      </label>
      {showOnTime && <>
        <p className="text-sm text-muted">{c("onTimeHint")} {c("timelyFields")}</p>
        <div className="grid grid-cols-2 gap-3">
          {PRAYER_TYPES.filter((key) => !key.endsWith("_safar")).map((key) => (
            <CountField key={key} name={`timely-${key}`} label={t(`names.${key}`)} optional />
          ))}
        </div>
      </>}
    </>
  );
}

export function readFemaleCalculation(form: FormData, start: string, end: string): FemaleCalculation {
  const source = form.get("source");
  const number = (key: string) => parseDecimal(String(form.get(key) ?? ""));
  const optional = (key: string) => form.get(key) ? number(key) : undefined;
  const text = (key: string) => String(form.get(key) ?? "");
  const payload: FemaleCalculation = {
    maturity_date: start,
    prayer_start_date: end,
    regular_cycle: source === "regular",
    hayd_data: source === "known" ? { use_total: true, total_hayd_days: number("total") }
      : source === "sample" ? { use_total: false, sample: {
        cycles: number("cycles"), hayd_days: number("sampleHayd"), days: number("sampleDays"),
      } } : { use_total: false, average_hayd: number("hayd"), cycle_length: optional("length") },
    births_data: [], miscarriages_data: [],
    menopause_date: text("menopause") || undefined,
    on_time: Object.fromEntries(PRAYER_TYPES.filter((key) => form.get("timely-" + key))
      .map((key) => [key, number("timely-" + key)])),
  };
  for (const prefix of form.getAll("event").map(String)) {
    const group = text(prefix + "kind") === "birth" ? payload.births_data : payload.miscarriages_data;
    group.push({
      conception_date: text(prefix + "begin"),
      date: text(prefix + "end"),
      nifas_days: number(prefix + "nifas"),
      cycle_resume_date: text(prefix + "resume") || undefined,
      hayd_after: optional(prefix + "hayd"),
      cycle_length_after: optional(prefix + "length"),
    });
  }
  return payload;
}

export function CalculationBreakdown({ result }: { result: FemaleResult }) {
  const c = useTranslations("calculation");
  const t = useTranslations("prayers");
  const types = PRAYER_TYPES.filter((key) => !key.endsWith("_safar"));
  const uniform = types.every((key) => result.counts[key] === result.counts.fajr);
  const final = Object.values(result.counts).reduce((a, b) => a + b, 0);
  const extra = Object.values(result.reserve).reduce((a, b) => a + b, 0);
  return (
    <div className="mt-2 space-y-1 text-sm text-muted">
      <p>{c(result.estimated ? "estimate" : "recorded")}</p>
      {result.used_default_cycle && <p>{c("assumed")}</p>}
      <p className="whitespace-pre-line">{c("summary", { days: result.period_days, nifas: result.nifas_days, hayd: result.hayd_days,
        base: result.period_days - result.nifas_days - result.hayd_days })}</p>
      {result.estimated && <p>{c("eligible", { days: result.eligible_days })}</p>}
      <p className="pt-1 text-foreground">{c("warning")}</p>
      {(uniform ? types.slice(0, 1) : types).map((key) => (
        <p key={key}>
          {uniform ? c("each") : t(`names.${key}`)} · {c("perType", {
            timely: result.on_time[key] ?? 0, before: result.counts[key] - result.reserve[key],
            extra: result.reserve[key], after: result.counts[key],
          })}
        </p>
      ))}
      <p className="pt-1 font-medium text-foreground">
        {c("allSix")} · {c("reserve", { before: final - extra, extra, after: final })}
      </p>
    </div>
  );
}
