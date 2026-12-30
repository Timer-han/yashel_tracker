"use client";

import { useDayRange } from "./use-day-range";
import { context } from "@/lib/calendar-rules";
import { ApiRequestError } from "@/lib/api-client";
import { memo, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { useLocale, useTranslations } from "next-intl";
import { editCalendar, type FastCalendar, type CalendarAction, type DayKind, type CalendarOptions, type Kaffarat, type Period } from "@/lib/statistics";
import { KaffaratPlans } from "./kaffarat-plans";
import { MonthPicker } from "./month-picker";
import styles from "./fast-calendar.module.css";
import { Button } from "./ui/button";
import { Card } from "./ui/card";

const wideScreen = () => window.matchMedia("(min-width: 64rem)").matches;
function onResize(callback: () => void) {
  const mq = window.matchMedia("(min-width: 64rem)");
  mq.addEventListener("change", callback);
  return () => mq.removeEventListener("change", callback);
}

const range = (n: number) => Array.from({ length: n }, (_, i) => i);
const date = (year: number, month: number, day = 1) => new Date(Date.UTC(year, month, day));
const iso = (d: Date) => d.toISOString().slice(0, 10);
const weekday = (d: Date) => (d.getUTCDay() + 6) % 7;
const monthOf = (day: string) => Number(day.slice(0, 4)) * 12 + Number(day.slice(5, 7)) - 1;
const fromMonth = (index: number, day = 1) => date(Math.floor(index / 12), index % 12, day);
const colors = ["var(--border)", ...range(6).map(i => `var(--activity-${i + 1})`)];
const labels = ["0", "1–5", "6–10", "11–15", "16–20", "21–25", "26+"];
const nav = "size-9 rounded-xl border border-border text-xl hover:bg-surface-raised disabled:opacity-30";
const link = "text-foreground underline decoration-primary-400 underline-offset-4";

function useDates() {
  const locale = useLocale();
  return (d: Date, options: Intl.DateTimeFormatOptions) =>
    d.toLocaleDateString(locale, { ...options, timeZone: "UTC" });
}

const PrayerCalendar = memo(function PrayerCalendar({ prayers, today }: { prayers: Record<string, number>; today: string }) {
  const t = useTranslations("calendar");
  const format = useDates();
  const current = Number(today.slice(0, 4));
  const [year, setYear] = useState(current);
  const [selected, setSelected] = useState(today);
  const total = Object.entries(prayers).reduce((sum, [day, n]) => day.startsWith(String(year)) ? sum + n : sum, 0);

  function grid(start: number, months: number) {
    const first = date(year, start);
    const offset = weekday(first);
    const length = (date(year, start + months).getTime() - first.getTime()) / 86400000;
    const columns = Math.ceil((length + offset) / 7);
    return <div className="grid gap-[2px] text-[10px] text-muted sm:gap-[3px] sm:text-xs"
      style={{ gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` }}>
      {range(months).map(i => {
        const d = date(year, start + i);
        const col = Math.floor(((d.getTime() - first.getTime()) / 86400000 + offset) / 7);
        return <span key={i} style={{ gridRow: 1, gridColumn: `${col + 1} / span 4` }}>
          {format(d, { month: "short" }).replace(".", "")}
        </span>;
      })}
      {range(length).map(i => {
        const day = iso(date(year, start, i + 1));
        const count = prayers[day] ?? 0;
        const label = `${day} · ${count}`;
        return <button key={day} title={label} aria-label={label} disabled={day > today}
          onClick={() => setSelected(day)} onFocus={() => setSelected(day)} onMouseEnter={() => day <= today && setSelected(day)}
          className={`aspect-square rounded-[2px] disabled:opacity-25 ${day === selected ? "outline-2 outline-gold-500" : ""}`}
          style={{ gridColumn: Math.floor((offset + i) / 7) + 1, gridRow: (offset + i) % 7 + 2,
            background: colors[Math.min(6, Math.ceil(count / 5))] }} />;
      })}
    </div>;
  }

  return <Card className="space-y-3 max-sm:p-3">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h2 className="text-lg font-semibold">{t("prayers")} · {total}</h2>
      <div className="flex items-center gap-3">
        <button className={nav} disabled={year <= 1000} aria-label={t("prevYear")}
          onClick={() => { setYear(year - 1); setSelected(`${year - 1}-12-31`); }}>‹</button>
        <strong>{year}</strong>
        <button className={nav} disabled={year >= current} aria-label={t("nextYear")}
          onClick={() => { setYear(year + 1); setSelected(year + 1 === current ? today : `${year + 1}-12-31`); }}>›</button>
      </div>
    </div>
    <div className="hidden md:block">{grid(0, 12)}</div>
    <div className="space-y-3 md:hidden">{grid(0, 6)}{grid(6, 6)}</div>
    <div className="flex flex-wrap items-center justify-between gap-3 text-sm">
      <span>{format(new Date(selected), { weekday: "short", day: "numeric", month: "long" })} · {prayers[selected] ?? 0}</span>
      <div className="flex flex-wrap gap-2 text-xs text-muted">
        {labels.map((label, i) => <span key={label} className="flex items-center gap-1">
          <i className="size-3 rounded-sm" style={{ background: colors[i] }} />{label}</span>)}
      </div>
    </div>
  </Card>;
});

type Props = {
  prayers: Record<string, number>;
  fasting: FastCalendar;
  periods: Period[];
  onChange: (data: FastCalendar) => void;
  refresh: () => Promise<void>;
};

const symbols = {
  regular:"M4 12l5 5L20 6",
  observed:"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M8 12l3 3 5-6",
  ramadan:"M21 15A9 9 0 0 1 9 3a9 9 0 1 0 12 12Z",
  missed:"M4 12h16",
  start:"M5 21V4q4-3 8 0t7 0v10q-4 3-7 0t-8 0",
  kaffarat:"M2 12l5 5 10-11M11 15l3 2 8-10",
  skip:"M6 6l12 12M18 6 6 18",
  clear:"M5 19h14M5 15l-2-2L14 2l7 7-10 10M8 8l7 7",
  today:"M7 3v4m10-4v4M3 10h18M4 5h16v16H4zM10 15h4",
  period:"M4 7v10M20 7v10M4 12h16",
};
type SymbolName = keyof typeof symbols;
type Choice = Exclude<CalendarAction, "cancel" | "archive" | "restore" | "create" | "restart">;

const status = (kind?: DayKind) => kind === "counted" ? "missed" : kind === "recorded" ? "regular" : kind;
const counted = (kind?: DayKind) => kind === "counted" || kind === "regular";

function SymbolIcon({ name }: { name: SymbolName }) {
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.3" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
    <path d={symbols[name]} />
  </svg>;
}

function Token({ name }: { name: SymbolName }) {
  return <span className={styles.token} data-kind={name}><SymbolIcon name={name}/></span>;
}

export function ActivityCalendars({ prayers, fasting, periods = [], onChange, refresh }: Props) {
  const t = useTranslations("calendar");
  const common = useTranslations("common");
  useEffect(()=>{
    if(window.location.hash==="#fast-calendar") document.getElementById("fast-calendar")?.scrollIntoView();
  },[]);
  const format = useDates();
  const { today, days, totals, kaffarats = [], owners = {} } = fasting;
  const [selectedId,setSelectedId] = useState<number>();

  const active = kaffarats.filter(k => !k.archived);
  const selectedPlan = active.find(k => k.id===selectedId) ?? active.find(k => k.progress && k.progress.streak<60) ?? active.find(k => !k.progress) ?? active[0];

  const plan = selectedPlan?.progress;
  const planLabel = (k: Kaffarat) => (k.title || t("kaffarat"))+" №"+k.number;
  const ownerOf = (day:string) => kaffarats.find(k => k.id === owners[day]);
  const [month, setMonth] = useState(monthOf(today));
  const [multi, setMulti] = useState(false);
  const [selection, setSelection] = useState<string[]>([]);
  const [choice, setChoice] = useState<Choice>("clear");
  const [include, setInclude] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const dialog = useRef<HTMLDialogElement>(null);
  const wide = useSyncExternalStore(onResize, wideScreen, () => false);
  const offset = plan ? 0 : 1;
  const first = wide ? Math.max(12000, Math.min(119997, month - offset)) : month;
  const last = first + (wide ? 2 : 0);
  const pretty = (day: string) => format(new Date(day), {day:"numeric",month:"short",year:"numeric"});
  const period = periods.find(([a,b]) => monthOf(a) <= last && monthOf(b) >= first);
  const blank = period ? range(30).map(i => iso(new Date(Date.parse(period[0]) + i*86400000)))
    .filter(d => d <= period[1] && d <= today && !days[d] && !selection.includes(d)) : [];
  const missed = totals.fasting_missed_days;
  const completed = totals.fasting_completed_days;
  const single = selection.length === 1;
  const adjustable = choice === "regular" || choice === "missed";
  const label = (name: SymbolName) => t(name === "regular" ? "madeUp" : name === "skip" ? "brokenDay" :
    name === "observed" ? "kept" : name === "missed" ? "lost" : name === "start" ? "setStart" :
      name === "kaffarat" ? "keptDay" : name);
  function choose(action: Choice, dates: string[]) {
    setChoice(action);
    const old = dates.length === 1 ? days[dates[0]] : undefined;
    const historical = dates.some(d => d < today);
    const useTotals = !(historical && (missed > 0 || completed > 0));
    setInclude(old && status(old) === action ? counted(old) :
      useTotals && (action !== "regular" || missed - completed >= dates.length));
  }
  const category = (d:string) => context(d,fasting,periods);
  function optionsFor(dates:string[]):Choice[] {
    if(!dates.length) return [];
    const key = category(dates[0]);
    const options:Choice[] = key==="blocked" ? [] : key==="ramadan" ? ["observed","missed"] :
      key==="regular" ? ["regular"] : dates.length===1 ? ["kaffarat","skip"] : ["kaffarat"];
    if(dates.some(d=>days[d])) options.push("clear");
    return options;
  }
  const choices = optionsFor(selection);
  const targetId = fasting.slots?.[selection[0]];
  const target = active.find(k=>k.id===targetId);
  function open(dates: string[]) {
    setError("");
    const options = optionsFor(dates);
    const old = dates.length===1 ? status(days[dates[0]]) : undefined;
    setSelection(dates);
    choose(old && options.includes(old) ? old : options[0] ?? "clear",dates);
    dialog.current?.showModal();
  }
  const dates = useDayRange(selection,setSelection,category,today);
  let nextMissed = missed, nextCompleted = completed;
  for (const d of selection) {
    const old = days[d];
    if (choice === "start" || (!single && status(old) === choice)) continue;
    nextMissed += Number(choice === "missed" && include) - Number(old === "counted");
    nextCompleted += Number(choice === "regular" && include) - Number(old === "regular");
  }
  const assigning = choice === "kaffarat" || choice === "skip";
  const locked = selection.some(d => ownerOf(d)?.archived);
  const invalid = nextCompleted - nextMissed > Math.max(0, completed - missed);
  async function save(op: CalendarAction, dates: string[], options: CalendarOptions) {
    if (busy) return false;
    setBusy(true);
    setError("");
    try {
      const updated = await editCalendar(fasting.revision, op, dates, options);
      onChange(updated);
      const added = updated.kaffarats?.find(k => !kaffarats.some(old => old.id===k.id));
      setSelectedId(added?.id ?? options.kaffarat_id ?? selectedPlan?.id);
      if (op === "start" || op === "restart") setMonth(monthOf(dates[0]));
      setMulti(false);
      setSelection([]);
      return true;
    } catch (e) {
      const key = e instanceof ApiRequestError && e.detail;
      setError(key && t.has(key) ? key : "error");
      await refresh();
      return false;
    } finally {
      dialog.current?.close();
      setBusy(false);
    }
  }

  function renderMonth(index: number) {
    const start = fromMonth(index);
    return <section key={index} className="min-w-0">
      <h3 className="mb-3 hidden text-center font-medium capitalize lg:block">{format(start,{month:"long",year:"numeric"})}</h3>
      <div className="grid grid-cols-7 gap-1 text-center tabular-nums">
        {range(7).map(i => <span className="mb-1 text-xs text-muted" key={i}>{format(date(2024,0,i+1),{weekday:"short"})}</span>)}
        {range(fromMonth(index+1,0).getUTCDate()).map(i => {
          const day = iso(fromMonth(index,i+1));
          const selected = multi && selection.includes(day);
          const inRun = fasting.slots?.[day];
          const begins = !!inRun && active.some(k=>k.id===inRun && k.attempts.some(a=>a.start===day));
          const holy = period && period[0] <= day && day <= period[1];
          const kind = status(days[day]) ?? (begins ? "start" : holy ? "ramadan" : inRun ? "period" : undefined);
          const owner = ownerOf(day) ?? active.find(k=>k.id===inRun);
          const text = [day,kind && label(kind),owner && planLabel(owner),begins && t("begin"),day === today && t("today")].filter(Boolean).join(" · ");
          return <button key={day} className={styles.cell} data-kind={kind} data-start={begins || undefined}
            data-position={day > today ? "future" : undefined} aria-current={day === today ? "date" : undefined}
            aria-label={text} title={text} aria-pressed={multi ? selected : undefined}
            disabled={busy || day > today || (category(day)==="blocked" && !days[day]) || (multi && !selected && (selection.length >= 60 || !!selection.length && category(selection[0])!==category(day)))}
            data-fast-day={day}
            onPointerDown={multi ? e=>dates.down(e,day) : undefined}
            onPointerMove={multi ? dates.move : undefined}
            onPointerUp={dates.finish} onPointerCancel={dates.finish} onLostPointerCapture={dates.finish}
            onClick={e => multi ? dates.tap(day,e.detail,e.ctrlKey || e.metaKey) : open([day])} style={i === 0 ? {gridColumnStart:weekday(start)+1} : undefined}>
            {owner && active.length > 1 && <span className="absolute left-1 top-0.5 text-[9px]">{owner.number}</span>}
            {i+1}{kind && kind !== "period" && <SymbolIcon name={kind}/>}
          </button>;
        })}
      </div>
    </section>;
  }

  return <>
    <PrayerCalendar prayers={prayers} today={today}/>
    <Card id="fast-calendar" className={`${styles.calendar} space-y-3 max-sm:p-3`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-base font-semibold sm:text-lg">{t("fasts")}</h2>
        <button aria-label={multi ? t("stop") : t("multi")} className="rounded-xl bg-surface-raised px-3 py-2 text-sm" onClick={() => {setMulti(!multi); setSelection([]); dates.reset();}}>
          <span className="sm:hidden">{multi ? t("close") : t("select")}</span>
          <span className="hidden sm:inline">{multi ? t("stop") : t("multi")}</span>
        </button>
      </div>
      <details className="group rounded-xl bg-surface-raised text-sm">
        <summary className="flex cursor-pointer list-none items-center gap-3 px-3 py-2.5">
          <span className="font-medium">{t("plural")}{active.length ? " · "+active.length : ""}</span>
          {plan && <span className="ml-auto truncate text-xs text-muted">{plan.problem ? t("fixPlan") : plan.skip ? t("skip") : plan.start>today ? pretty(plan.start) : t("streak",{n:plan.streak})}</span>}
          <svg aria-hidden className="ml-auto size-4 shrink-0 group-open:rotate-180" viewBox="0 0 16 16" fill="none" stroke="currentColor"><path d="m3 6 5 5 5-5"/></svg>
        </summary>
        <KaffaratPlans data={fasting} periods={periods} key={selectedPlan?.id ?? "new"} items={kaffarats} selected={selectedPlan} today={today}
        busy={busy} pretty={pretty} label={planLabel} save={save} jump={day => setMonth(monthOf(day))}
        select={item => {setSelectedId(item.id); if(item.progress) setMonth(monthOf(item.progress.first));}}/>
      </details>
      {error && <p role="alert" className="text-sm text-red-500">{t(error)}</p>}
      <div className="flex items-center gap-1.5">
        <button className={nav} disabled={month <= 12000} aria-label={t("prev")} onClick={() => setMonth(month-1)}>‹</button>
        <MonthPicker month={month} periods={periods} onChange={setMonth}/>
        <button className={nav} disabled={month >= 119999} aria-label={t("next")} onClick={() => setMonth(month+1)}>›</button>
        <button className="grid size-9 shrink-0 place-items-center text-sm font-medium sm:w-auto" title={t("today")} aria-label={t("today")} onClick={() => setMonth(monthOf(today))}>
          <span className="hidden sm:inline">{t("today")}</span>
          <span className="size-6 sm:hidden"><SymbolIcon name="today"/></span>
        </button>
      </div>

      {period && <p className="text-sm text-muted">{t("ramadan")} · {pretty(period[0])} – {pretty(period[1])} · {period[2] === "dumrf" ? t("dumrf") : t("estimate")}</p>}
      {multi && <div className="sticky top-1 z-10 flex flex-wrap items-center gap-3 rounded-xl border border-border bg-surface p-2 text-sm">
        <p className="flex-1 basis-32 text-xs" role="status">{t(dates.warning ? "rangeLimit" : "manyHint")}</p>
        {blank.length > 0 && (!selection.length || category(selection[0])==="ramadan") && selection.length+blank.length <= 60 &&
          <button className={link} onClick={() => {dates.reset();setSelection([...selection,...blank]);}}>{t("allBlank",{n:blank.length})}</button>}
        <Button disabled={!selection.length || busy} onClick={() => open(selection)}>{t("apply",{n:selection.length})}</Button>
      </div>}
      {Object.keys(days).some(d => ["kaffarat","skip"].includes(days[d]) && !owners[d]) &&
        <p className="text-sm text-muted">{t("unassigned")}</p>}

      <div data-selecting={multi || undefined} className="mx-auto grid max-w-md gap-6 lg:max-w-none lg:grid-cols-3">
        {range(last-first+1).map(i => renderMonth(first+i))}
      </div>
      <details className="border-t border-border pt-2 text-xs text-muted">
        <summary className="cursor-pointer py-1">{t("legend")} · {t("zone")}</summary>
        <div className="mt-2 flex flex-wrap gap-x-4 gap-y-2">
        {(["regular","ramadan","observed","missed","kaffarat","skip","today",...(plan ? ["period"] : [])] as SymbolName[]).map(name =>
          <span key={name} className="flex items-center gap-1.5"><Token name={name}/>{label(name)}</span>)}
        </div>
      </details>
      <dialog ref={dialog} aria-labelledby="edit-day" className="fixed inset-0 m-auto max-h-[92dvh] w-[min(94vw,420px)] overflow-auto rounded-2xl bg-surface p-4 text-foreground backdrop:bg-black/50">
        <h3 id="edit-day" className="mb-3 font-semibold">{single ? pretty(selection[0]) : t("selected",{n:selection.length})}</h3>
        <div className="grid gap-1 text-sm">
          {choices.map(x =>
            <button key={x} aria-pressed={choice === x} onClick={() => choose(x,selection)}
              className={`flex min-h-11 items-center gap-3 rounded-xl border px-2 text-left ${choice === x ? "border-primary-400 bg-primary-500/10" : "border-transparent hover:bg-surface-raised"}`}>
              <Token name={x}/>{label(x)}
              <span className={`ml-auto size-4 rounded-full ${choice === x ? "border-[5px] border-primary-500" : "border border-muted"}`}/>
            </button>)}
        </div>
        {target && <p className="mt-2 text-sm">{planLabel(target)}</p>}
        {locked && <p role="alert" className="mt-2 text-sm">{t("locked")}</p>}
        {choice==="skip" && <p className="mt-2 text-sm">{t("skipHint")}</p>}
        {adjustable && <label className="mt-3 flex items-start gap-2 rounded-xl bg-surface-raised p-3 text-sm">
          <input type="checkbox" className="mt-0.5 size-4 shrink-0 accent-primary-500" checked={include} onChange={e => setInclude(e.target.checked)}/>
          <span>{t("include")}<small className="block text-muted">{t("includeHint")}</small></span>
        </label>}
        {(adjustable || nextCompleted!==completed || nextMissed!==missed) && <>
          <div className="my-3 grid gap-1 text-sm tabular-nums" aria-live="polite">
            <div className="flex justify-between"><span>{t("missedTotal")}</span><strong>{missed} → {nextMissed}</strong></div>
            <div className="flex justify-between"><span>{t("doneTotal")}</span><strong>{completed} → {nextCompleted}</strong></div>
            {invalid && <p role="alert" className="text-sm text-red-500">{t("insufficient")}</p>}
          </div>
        </>}
        <div className="mt-3 flex justify-end gap-2">
          <Button variant="secondary" onClick={() => dialog.current?.close()}>{t("close")}</Button>
          <Button disabled={busy || invalid || locked || !choices.includes(choice)}
            onClick={() => save(choice,selection,{include:adjustable ? include : undefined,kaffarat_id:assigning ? targetId : undefined})}>{common("save")}</Button>
        </div>
      </dialog>
    </Card>
  </>;
}
