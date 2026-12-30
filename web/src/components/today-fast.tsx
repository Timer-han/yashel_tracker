"use client";

import {useEffect, useState} from "react";
import {useTranslations} from "next-intl";
import {Link} from "@/i18n/navigation";
import {context} from "@/lib/calendar-rules";
import {editCalendar, fetchFastingCalendar} from "@/lib/statistics";

export function TodayFast({onChange}:{onChange:()=>void}) {
  const t = useTranslations("calendar");
  const [snapshot,setSnapshot] = useState<Awaited<ReturnType<typeof fetchFastingCalendar>>>();
  const [undo,setUndo] = useState("");
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState(false);
  useEffect(()=>{
    let active=true;
    async function refresh(){
      try {
        const data = await fetchFastingCalendar();
        if(active) setSnapshot(data);
      } catch { if(active) setError(true); }
    }
    void refresh();
    window.addEventListener("focus",refresh);
    return ()=>{active=false;window.removeEventListener("focus",refresh);};
  },[]);
  const fasting = snapshot?.fasting;
  if(!fasting) return error ? <Link href="/statistics#fast-calendar">{t("fasts")}</Link> : null;
  const {today,revision,days,totals} = fasting;
  const kind = context(today,fasting,snapshot.periods);
  const plan = fasting.kaffarats.find(k=>k.id===kind);
  const action = kind==="ramadan" ? "observed" : plan ? "kaffarat" : "regular";
  const counted = action==="regular" && totals.fasting_remaining_days>0;
  const mark = days[today];
  const label = mark==="regular" || mark==="recorded" ? "madeUp" : mark==="kaffarat" ? "keptDay" :
    mark==="skip" ? "brokenDay" : mark==="observed" ? "kept" : "lost";
  async function save(missed=false){
    if(!snapshot || busy) return;
    if(missed && !window.confirm(t(plan?"skipHint":"missConfirm"))) return;
    const change = missed ? plan ? "skip" : "missed" : action;
    setBusy(true);
    setError(false);
    try {
      const updated = await editCalendar(revision,mark?"clear":change,[today],mark?{}:
        {kaffarat_id:plan?.id,include:change==="missed"?true:change==="regular"?counted:undefined});
      setSnapshot({...snapshot,fasting:updated});
      setUndo(mark?"":updated.revision);
      if(change==="regular" || change==="missed" || mark==="counted") onChange();
    } catch {
      setError(true);
      try {setSnapshot(await fetchFastingCalendar());} catch {setSnapshot(undefined);}
    } finally {setBusy(false);}
  }
  return <section className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-border bg-surface px-3 py-2 text-sm">
    <Link href="/statistics#fast-calendar" className="underline decoration-primary-400 underline-offset-4">{t("fasts")}</Link>
    {mark && <span role="status">{t("today")} · {t(label)}</span>}
    {kind==="blocked" ? <span>{t("fixPlan")}</span> : (!mark || undo===revision) &&
      <button disabled={busy} className="rounded-xl bg-primary-500/15 px-3 py-2 font-medium hover:bg-primary-500/25" onClick={()=>save()}>
        {mark?t("undo"):plan?t("quickPlan",{n:plan.number}):t(action==="observed"?"quickRamadan":counted?"quickRegular":"quickRecord")}
      </button>}
    {!mark && (plan || kind==="ramadan") && <button disabled={busy} className="rounded-xl border border-border px-3 py-2" onClick={()=>save(true)}>{t("missed")}</button>}
    {error && <p role="alert">{t("error")}</p>}
  </section>;
}
