"use client";

import { useId, useRef, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import type { Period } from "@/lib/statistics";

export function MonthPicker({ month, periods, onChange }: {
  month: number; periods: Period[]; onChange: (month: number) => void;
}) {
  const t = useTranslations("calendar");
  const locale = useLocale();
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [index, setIndex] = useState(0);
  const year = Math.floor(month / 12);
  const number = query.match(/\d{4}/)?.[0];
  const target = number ? Number(number) : year;
  const needle = query.replace(/\d/g, "").trim().toLocaleLowerCase();
  const formatter = new Intl.DateTimeFormat(locale, {month:"long", timeZone:"UTC"});
  const label = (m: number) => formatter.format(new Date(Date.UTC(2020, m % 12, 1))) + " " + Math.floor(m / 12);
  const matches = (text: string) => text.toLocaleLowerCase().includes(needle);
  const options = Array.from({length:12}, (_, i) => target * 12 + i)
    .filter(m => m >= 12000 && m <= 119999 && matches(label(m)))
    .map(m => ({m, text:label(m)}));
  for (const [first] of periods) {
    if (!first.startsWith(String(target))) continue;
    const m = target * 12 + Number(first.slice(5,7)) - 1;
    const text = t("ramadan") + " · " + label(m);
    if (matches(text)) options.unshift({m,text});
  }
  function choose(m: number) {
    onChange(m);
    setOpen(false);
    input.current?.blur();
  }
  function move(i: number) {
    if (!options.length) return;
    const next = (i + options.length) % options.length;
    setIndex(next);
    document.getElementById(id + "-" + next)?.scrollIntoView({block:"nearest"});
  }
  return <div className="relative min-w-0 flex-1 sm:max-w-60" onBlur={e => {
    if (!e.currentTarget.contains(e.relatedTarget)) setOpen(false);
  }}>
    <input ref={input} role="combobox" aria-label={t("jump")} aria-expanded={open} aria-autocomplete="list"
      aria-controls={id} aria-activedescendant={open && options[index] ? id + "-" + index : undefined}
      className="h-10 w-full rounded-xl border border-border bg-surface pl-2 pr-6 text-sm sm:pl-3 sm:pr-8 sm:text-base font-medium capitalize outline-primary-400"
      placeholder={t("search")} value={open ? query : label(month)} autoComplete="off"
      onFocus={() => {setOpen(true); setQuery(""); setIndex(0);}}
      onChange={e => {setQuery(e.target.value); setIndex(0); setOpen(true); document.getElementById(id)?.scrollTo(0,0);}}
      onKeyDown={e => {
        if (e.key === "Escape") input.current?.blur();
        if (e.key === "ArrowDown" || e.key === "ArrowUp") {
          e.preventDefault(); move(index + (e.key === "ArrowDown" ? 1 : -1));
        }
        if (e.key === "Enter") {e.preventDefault(); if(options[index]) choose(options[index].m);}
      }}/>
    <svg aria-hidden className="pointer-events-none absolute top-3 right-1.5 size-4 sm:right-3" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.6"><path d="m3 6 5 5 5-5"/></svg>
    {open && <div id={id} role="listbox" className="absolute left-0 z-30 mt-1 max-h-60 w-full min-w-48 overflow-auto rounded-xl border border-border bg-surface p-1 shadow-xl">
      {!options.length && <div className="p-2 text-sm text-muted">{t("noMonth")}</div>}
      {options.map(({m,text},i) => <button type="button" key={text} id={id+"-"+i} tabIndex={-1}
        role="option" aria-selected={i === index} onMouseDown={e => e.preventDefault()} onClick={() => choose(m)}
        className={`block w-full rounded-lg px-3 py-2 text-left text-sm capitalize hover:bg-surface-raised ${i === index ? "bg-primary-500/15" : ""}`}>{text}</button>)}
    </div>}
  </div>;
}
