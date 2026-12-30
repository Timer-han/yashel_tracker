"use client";

import {useState} from "react";
import {useLocale, useTranslations} from "next-intl";
import type {Period} from "@/lib/statistics";
import {shift} from "@/lib/calendar-rules";
import {MonthPicker} from "./month-picker";

export function StartPicker({value,periods,pretty,check,onChange}:{
  value:string; periods:Period[]; pretty:(d:string)=>string;
  check:(d:string)=>string|null; onChange:(d:string)=>void;
}) {
  const t = useTranslations("calendar");
  const locale = useLocale();
  const [open,setOpen] = useState(false);
  const [month,setMonth] = useState(Number(value.slice(0,4))*12+Number(value.slice(5,7))-1);
  const [reason,setReason] = useState<string|null>(null);
  const first = new Date(Date.UTC(0,0,1));
  first.setUTCFullYear(Math.floor(month/12),month%12,1);
  const count = new Date(Date.UTC(first.getUTCFullYear(),month%12+1,0)).getUTCDate();
  const weekday = new Intl.DateTimeFormat(locale,{weekday:"short",timeZone:"UTC"});
  return <div className="relative grid gap-1" onKeyDown={e=>{if(e.key==="Escape") setOpen(false);}}
    onBlur={e=>{if(!e.currentTarget.contains(e.relatedTarget)) setOpen(false);}}>
    {t("begin")}
    <button type="button" className="flex items-center justify-between gap-4 rounded-xl border border-border bg-surface px-3 py-2" aria-expanded={open}
      onClick={()=>{setOpen(!open);setReason(null);}}>{pretty(value)} <span aria-hidden>▾</span></button>
    {open && <div role="group" aria-label={t("begin")} className="absolute left-0 top-full z-40 mt-1 w-[min(20rem,80vw)] space-y-3 rounded-2xl border border-border bg-surface p-3 shadow-xl">
      <div className="flex items-center gap-1">
        <button type="button" className="size-9 text-xl" aria-label={t("prev")} disabled={month<=1900*12} onClick={()=>setMonth(month-1)}>‹</button>
        <MonthPicker month={month} periods={periods} onChange={setMonth}/>
        <button type="button" className="size-9 text-xl" aria-label={t("next")} disabled={month>=2100*12+11} onClick={()=>setMonth(month+1)}>›</button>
      </div>
      <div className="grid grid-cols-7 gap-1 text-center tabular-nums">
        {Array.from({length:7},(_,i)=><span className="text-xs text-muted" key={i}>{weekday.format(Date.UTC(2024,0,i+1))}</span>)}
        {Array.from({length:count},(_,i)=>{
          const day = shift(first.toISOString().slice(0,10),i);
          const issue = check(day);
          return <button type="button" key={day} aria-label={pretty(day)} aria-pressed={day===value}
            aria-disabled={!!issue} title={issue ? t(issue) : pretty(day)}
            className={`aspect-square rounded-lg ${issue?"text-muted line-through":day===value?"bg-primary-600 text-white":"bg-surface-raised hover:bg-primary-500/20"}`}
            style={!i?{gridColumnStart:(first.getUTCDay()+6)%7+1}:undefined}
            onClick={()=>{setReason(issue); if(!issue){onChange(day);setOpen(false);}}}>{i+1}</button>;
        })}
      </div>
      <p className="text-xs text-muted" aria-live="polite">{t(reason ?? "dateHelp")}</p>
    </div>}
  </div>;
}
