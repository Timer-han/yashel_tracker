"use client";

import { useRef, useState } from "react";
import { useTranslations } from "next-intl";
import {StartPicker} from "./start-picker";
import {shift,startProblem} from "@/lib/calendar-rules";
import type { FastCalendar, Period, CalendarAction, CalendarOptions, Kaffarat } from "@/lib/statistics";
import { Button } from "./ui/button";

type Props = {
  data: FastCalendar; periods: Period[]; items: Kaffarat[];
  selected?: Kaffarat;
  today: string;
  busy: boolean;
  pretty: (day: string) => string;
  label: (item: Kaffarat) => string;
  select: (item: Kaffarat) => void;
  jump: (day: string) => void;
  save: (op: CalendarAction, dates: string[], options: CalendarOptions) => Promise<boolean>;
};

export function KaffaratPlans({data,periods,items,selected,today,busy,pretty,label,select,jump,save}: Props) {
  const t = useTranslations("calendar");
  const [adding,setAdding] = useState(false);
  const [quantity,setQuantity] = useState("1");
  const [title,setTitle] = useState("");
  const [start,setStart] = useState(today);
  const [operation,setOperation] = useState<"start"|"restart"|null>(null);
  const active = items.filter(p => !p.archived);
  const archived = items.filter(p => p.archived);
  const done = active.filter(p => p.progress?.streak === 60).length;
  const progress = selected?.progress;
  const latest = selected?.attempts.at(-1);
  const control = "rounded-xl border border-border bg-surface px-3 py-2 text-sm";
  const check = (day:string) => selected ? startProblem(day,data,periods,selected,operation==="restart") : null;
  const issue = operation && check(start);
  const suggestion = issue && issue!=="outsideMarks" && issue!=="calendarRange"
    ? Array.from({length:366},(_,i)=>shift(start,i+1)).find(day=>!check(day)) : null;
  const confirm = useRef<HTMLDialogElement>(null);
  const [pending,setPending] = useState<Kaffarat>();
  const remove = (item:Kaffarat) => <button className="px-2 py-2 text-red-500" disabled={busy} onClick={()=>{
    setPending(item);
    confirm.current?.showModal();
  }}>{t("cancel")}</button>;
  const link = "underline decoration-primary-400 underline-offset-4";
  return <div className="space-y-3 border-t border-border p-3 text-sm">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <div>

        {active.length > 0 && <p className="mt-1 text-xs text-muted">{t("summary",{total:active.length,done,left:active.length-done})}</p>}
      </div>
      <button className={control} disabled={busy} onClick={() => setAdding(!adding)}>{adding ? t("close") : t("addPlan")}</button>
    </div>
    {adding && <form className="flex flex-wrap items-end gap-2" onSubmit={async e => {
      e.preventDefault();
      if (await save("create",[],{quantity:Number(quantity),title:quantity === "1" ? title.trim() : undefined})) {
        setAdding(false); setTitle(""); setQuantity("1"); setOperation(null);
      }
    }}>
      <label className="grid gap-1">{t("quantity")}
        <input type="number" min="1" max="100" step="1" required className={control+" w-24"} value={quantity} onChange={e => setQuantity(e.target.value)}/>
      </label>
      {quantity === "1" && <label className="grid min-w-0 flex-1 gap-1">{t("title")}
        <input type="text" maxLength={64} className={control+" min-w-0"} value={title} onChange={e => setTitle(e.target.value)}/>
      </label>}
      <Button disabled={busy}>{t("create")}</Button>
    </form>}
    {active.length > 1 && <div className="flex gap-2 overflow-x-auto pb-1">
      {active.map(item => <button key={item.id} aria-pressed={item.id===selected?.id}
        disabled={busy} onClick={() => {select(item);setOperation(null);}}
        className={`max-w-56 shrink-0 rounded-xl border px-3 py-2 text-left ${selected?.id===item.id ? "border-primary-400 bg-primary-500/10" : "border-border hover:bg-surface-raised"}`}>
        <span className="block truncate font-medium">{label(item)}</span>
        <span className="mt-1 block text-xs text-muted">{!item.progress ? t("notStarted") : item.progress.streak === 60 ? t("done") :
          item.progress.start > today ? pretty(item.progress.start) : t("streak",{n:item.progress.streak})}</span>
        <span className="mt-2 block h-1.5 overflow-hidden rounded-full bg-border"><span className="block h-full bg-primary-500" style={{width: ((item.progress?.streak ?? 0)/60*100)+"%"}}/></span>
      </button>)}
    </div>}
    {selected && <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-3">
        {active.length===1 && <strong className="break-all">{label(selected)}</strong>}
        {progress && <button className={link} onClick={() => jump(progress.first)}>{pretty(progress.first)} – {pretty(progress.until)}</button>}
      </div>
      {progress?.problem && <p role="alert">{t(progress.problem)}</p>}
      {progress?.skip && <p className="text-muted">{t("broken")}</p>}
      <div className="flex flex-wrap gap-2">
        {(progress?.problem || progress?.streak !== 60) && <button className={control} onClick={() => {setOperation("start"); setStart(latest?.start ?? today);}}>{latest ? t("moveStart") : t("beginPlan")}</button>}
        {latest && progress?.streak !== 60 && <button className={control} onClick={() => {setOperation("restart");setStart(today);}}>{t("restart")}</button>}
        <button className={control} disabled={busy} onClick={() => save("archive",[],{kaffarat_id:selected.id})}>{t("archive")}</button>
        {remove(selected)}
      </div>
      {operation && <form className="flex flex-wrap items-end gap-2" onSubmit={async e => {
        e.preventDefault();
        if (!issue && await save(operation,[start],{kaffarat_id:selected.id})) setOperation(null);
      }}>
        <p className="w-full text-muted">{operation==="restart" ? t("restartHint") : t("planHint")}</p>
        <StartPicker key={operation+start} value={start} periods={periods} pretty={pretty} check={check} onChange={setStart}/>
        <Button disabled={busy || !!issue}>{latest && operation==="start" ? t("saveDate") : t("start")}</Button>
        <button type="button" className={control} onClick={() => setOperation(null)}>{t("close")}</button>
        <p className="w-full text-sm text-muted" aria-live="polite">{issue ? t(issue) : pretty(start)+" – "+pretty(shift(start,59))}</p>
        {suggestion && <button type="button" className={link} onClick={()=>setStart(suggestion)}>{t("freeDate")} · {pretty(suggestion)}</button>}
      </form>}
      {latest && <details>
        <summary className="cursor-pointer text-muted">{t("attempts")}</summary>
        {selected.attempts.map((a,i) => <div key={a.id} className="mt-2 rounded-xl bg-surface-raised p-3">
          <button className={link} onClick={() => jump(a.start)}>{t("attempt",{n:i+1})} · {pretty(a.start)}</button>
          {a.runs.map(run => <div key={run.first} className="mt-2 flex flex-wrap justify-between gap-1 text-xs">
            <button onClick={() => jump(run.first)}>{pretty(run.first)} – {pretty(run.last)}</button>
            <strong>{run.length} / 60</strong>
          </div>)}
        </div>)}
      </details>}
    </div>}
    {archived.length > 0 && <details>
      <summary className="cursor-pointer">{t("archived")} · {archived.length}</summary>
      {archived.map(item => <div className="mt-2 flex flex-wrap items-center justify-between gap-2" key={item.id}>
        <span className="break-all">{label(item)} · {item.progress?.streak ?? 0}/60</span>
        <button className={control} disabled={busy} onClick={() => save("restore",[],{kaffarat_id:item.id})}>{t("restore")}</button>{remove(item)}
      </div>)}
    </details>}
    <dialog ref={confirm} aria-labelledby="remove-title" aria-describedby="remove-description"
      className="fixed inset-0 m-auto w-[min(92vw,380px)] rounded-2xl border border-border bg-surface p-5 text-foreground shadow-xl backdrop:bg-black/50">
      <h3 className="break-words text-base font-semibold" id="remove-title">{pending && label(pending)}</h3>
      <p id="remove-description" className="my-3 leading-relaxed text-muted">{t("confirm")}</p>
      <div className="flex flex-wrap justify-end gap-2">
        <Button variant="secondary" disabled={busy} onClick={()=>confirm.current?.close()}>{t("close")}</Button>
        <button disabled={busy} className="rounded-lg bg-red-700 px-4 py-2 font-medium text-white hover:bg-red-800 disabled:opacity-50"
          onClick={async ()=>{
            if(!pending || busy) return;
            await save("cancel",[],{kaffarat_id:pending.id});
            confirm.current?.close();
          }}>{t("cancel")}</button>
      </div>
    </dialog>
    <details className="text-muted"><summary className="cursor-pointer">{t("how")}</summary><p className="mt-1">{t("rule")}</p></details>
  </div>;
}
