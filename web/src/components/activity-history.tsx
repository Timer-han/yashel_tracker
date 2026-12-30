"use client";

import { useEffect, useRef, useState } from "react";
import { useLocale, useTranslations } from "next-intl";

import { fetchFastingHistory, type FastingHistoryItem } from "@/lib/fasting";
import { fetchPrayerHistory, PRAYER_TYPES, type PrayerHistoryItem } from "@/lib/prayers";

const PAGE_SIZE = 20;
const actions = new Set([
  "add", "remove", "add_missed", "set", "update", "undo_missed", "undo_completed", "reset_completed", "reset",
]);

type HistoryProps = { section: "prayers" | "fasting" };
type Entry = PrayerHistoryItem | FastingHistoryItem;

function Values({ before, after }: { before: number; after: number }) {
  const t = useTranslations("history");
  return (
    <>
      <span className="sr-only">{t("change", { before, after })}</span>
      <span aria-hidden="true">{before} <span className="text-muted">→</span> {after}</span>
    </>
  );
}

function FastingEntry({ entry, time }: { entry: FastingHistoryItem; time: string }) {
  const t = useTranslations("fasting");
  const {
    action, missed_before: missedBefore, missed_after: missedAfter,
    completed_before: completedBefore, completed_after: completedAfter,
  } = entry;
  const title = action === "completed" && completedAfter < completedBefore ? "undoCompleted"
    : action === "missed" && missedAfter < missedBefore ? "undoMissed" : action;
  return (
    <li className="space-y-1 py-3 text-sm">
      <div className="mb-2 flex items-baseline justify-between gap-2">
        <p className="font-semibold">{t(`history.${title}`)}</p>
        <span className="shrink-0 text-xs text-muted">
          {t(`history.${entry.source}`)} · <time dateTime={entry.created_at}>{time}</time>
        </span>
      </div>
      <dl className="grid grid-cols-[1fr_auto] gap-x-3 gap-y-1">
        {missedBefore !== missedAfter && (
          <>
            <dt className="text-muted">{t("missedLabel")}</dt>
            <dd className="text-right wrap-anywhere"><Values before={missedBefore} after={missedAfter} /></dd>
          </>
        )}
        {completedBefore !== completedAfter && (
          <>
            <dt className="text-muted">{t("completedLabel")}</dt>
            <dd className="text-right wrap-anywhere"><Values before={completedBefore} after={completedAfter} /></dd>
          </>
        )}
        <dt>{t("remainingLabel")}</dt>
        <dd className="text-right font-semibold wrap-anywhere">
          <Values before={Math.max(0, missedBefore - completedBefore)} after={Math.max(0, missedAfter - completedAfter)} />
        </dd>
      </dl>
    </li>
  );
}

function HistoryEntries({ section }: HistoryProps) {
  const t = useTranslations();
  const locale = useLocale();
  const [entries, setEntries] = useState<Entry[]>([]);
  const [request, setRequest] = useState<{ beforeId?: number }>({});
  const [status, setStatus] = useState<"loading" | "error" | "more" | "end">("loading");

  useEffect(() => {
    const controller = new AbortController();
    // Одна дополнительная запись позволяет скрыть кнопку на последней странице.
    const fetchHistory = section === "prayers" ? fetchPrayerHistory : fetchFastingHistory;
    fetchHistory(PAGE_SIZE + 1, request.beforeId, controller.signal)
      .then((page) => {
        if (controller.signal.aborted) return;
        setEntries((current) => [...current, ...page.slice(0, PAGE_SIZE)]);
        setStatus(page.length > PAGE_SIZE ? "more" : "end");
      })
      .catch(() => {
        if (!controller.signal.aborted) setStatus("error");
      });
    return () => controller.abort();
  }, [section, request]);

  // В браузерах без татарской локали используем привычную дату ДД.ММ.ГГГГ.
  const hasLocale = Intl.DateTimeFormat.supportedLocalesOf(locale).length > 0;
  const day = new Intl.DateTimeFormat([locale, "ru-RU"], hasLocale
    ? { dateStyle: "long" } : { year: "numeric", month: "2-digit", day: "2-digit" });
  const time = new Intl.DateTimeFormat([locale, "ru-RU"], { hour: "2-digit", minute: "2-digit" });
  const groups = new Map<string, Entry[]>();
  for (const entry of entries) {
    const date = day.format(new Date(entry.created_at));
    const group = groups.get(date);
    if (group) group.push(entry);
    else groups.set(date, [entry]);
  }

  return (
    <div className="overflow-y-auto overscroll-contain px-4 pb-3 sm:px-6" aria-busy={status === "loading"}>
      {Array.from(groups, ([date, items]) => (
        <section key={date}>
          <h3 className="pt-4 pb-1 text-sm font-semibold text-muted">{date}</h3>
          <ol className="divide-y divide-border tabular-nums">
            {items.map((entry) => {
              if ("missed_before" in entry) {
                return <FastingEntry key={entry.id} entry={entry} time={time.format(new Date(entry.created_at))} />;
              }
              const { id, prayer_type, action, previous_value, new_value } = entry;
              const name = PRAYER_TYPES.some((key) => key === prayer_type)
                ? t(`prayers.names.${prayer_type}`) : t("prayers.title");
              const label = t(`prayers.history.${actions.has(action) ? action : "changed"}`, { count: entry.amount });
              return (
                <li key={id} className="flex items-center justify-between gap-3 py-3">
                  <div className="min-w-0">
                    <p className="font-semibold">{action === "reset" ? label : name}</p>
                    {action !== "reset" && (
                      <p className={action === "add" ? "text-sm font-medium text-primary-600 [.dark_&]:text-primary-300" : "text-sm text-muted"}>
                        {label}
                      </p>
                    )}
                  </div>
                  <div className="max-w-[55%] shrink-0 text-right text-sm">
                    <time dateTime={entry.created_at} className="block text-xs text-muted">
                      {time.format(new Date(entry.created_at))}
                    </time>
                    {action !== "reset" && (
                      <p className="mt-1 font-medium wrap-anywhere">
                        <Values before={previous_value} after={new_value} />
                      </p>
                    )}
                  </div>
                </li>
              );
            })}
          </ol>
        </section>
      ))}
      {status === "end" && entries.length === 0 && (
        <p className="py-6 text-sm text-muted">{t(`${section}.history.empty`)}</p>
      )}
      {status === "loading" && <p role="status" className="py-5 text-center text-sm text-muted">{t("common.loading")}</p>}
      {status === "error" && <p role="alert" className="py-3 text-sm">{t("history.error")}</p>}
      {(status === "more" || status === "error") && (
        <button
          type="button"
          className="my-2 min-h-11 w-full cursor-pointer rounded-xl border border-border text-sm font-medium hover:bg-surface-raised"
          onClick={() => {
            setStatus("loading");
            setRequest({ beforeId: entries.at(-1)?.id });
          }}
        >
          {t(status === "error" ? "common.retry" : "history.more")}
        </button>
      )}
    </div>
  );
}

export function ActivityHistory({ section }: HistoryProps) {
  const t = useTranslations();
  const title = t(`${section}.history.title`);
  const headingId = `${section}-history-title`;
  const dialog = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState(false);

  return (
    <>
      <button
        type="button"
        className="flex min-h-11 cursor-pointer items-center gap-1 text-sm font-medium hover:underline"
        aria-haspopup="dialog"
        aria-label={section === "fasting" ? title : undefined}
        onClick={() => {
          dialog.current?.showModal();
          setOpen(true);
        }}
      >
        <svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
          <path d="M3 4v6h6M3 10a9 9 0 1 1 2 8M12 7v5l3 2" />
        </svg>
        {t("history.button")}
      </button>
      <dialog
        ref={dialog}
        aria-labelledby={headingId}
        onClose={() => setOpen(false)}
        className="m-auto max-h-[85dvh] w-[calc(100%-1.5rem)] max-w-lg flex-col overflow-hidden rounded-2xl border border-border bg-surface text-foreground shadow-xl backdrop:bg-black/50 open:flex"
      >
        <header className="flex shrink-0 items-center justify-between border-b border-border py-2 pr-2 pl-4 sm:pl-6">
          <h2 id={headingId} className="text-lg font-semibold">{title}</h2>
          <button
            type="button"
            className="grid size-11 cursor-pointer place-items-center rounded-full hover:bg-surface-raised"
            aria-label={t("history.close")}
            onClick={() => dialog.current?.close()}
          >
            <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
              <path d="M6 6l12 12M6 18 18 6" />
            </svg>
          </button>
        </header>
        {open && <HistoryEntries section={section} />}
      </dialog>
    </>
  );
}
