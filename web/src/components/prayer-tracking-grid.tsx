"use client";

import { useEffect, useRef, useState } from "react";
import { useTranslations } from "next-intl";

import { ApiRequestError } from "@/lib/api-client";
import {
  PRAYER_TYPES,
  markPrayer,
  resetPrayers,
  undoPrayerMark,
  type PrayerItem,
  type PrayerType,
} from "@/lib/prayers";

import styles from "./prayer-tracking-grid.module.css";

type Props = {
  prayers: PrayerItem[];
  savedSafar?: PrayerType;
  reload: () => Promise<void>;
  onEdit: (type: PrayerType) => void;
  pending: boolean;
  setPending: (value: boolean) => void;
};

type Mark = { id: number; type: PrayerType; action: "complete" | "miss" };
const regular = PRAYER_TYPES.filter((type) => !type.endsWith("_safar"));
const safar = PRAYER_TYPES.filter((type) => type.endsWith("_safar"));

export function PrayerTrackingGrid({ prayers, savedSafar, reload, onEdit, pending, setPending }: Props) {
  const t = useTranslations("prayers");
  const [last, setLast] = useState<Mark | null>(null);
  const [error, setError] = useState<string | null>(null);
  const byType = new Map(prayers.map((p) => [p.prayer_type, p]));
  const savedRow = useRef<HTMLLIElement>(null);
  const [safarOpen, setSafarOpen] = useState(() => {
    const outstanding = prayers.filter((p) => p.remaining > 0);
    return Boolean(savedSafar) || (outstanding.length > 0 && outstanding.every((p) => p.prayer_type.endsWith("_safar")));
  });

  useEffect(() => {
    savedRow.current?.scrollIntoView({ block: "nearest" });
  }, [savedSafar]);

  useEffect(() => {
    if (!last && !error) return;
    const timer = setTimeout(() => {
      setLast(null);
      setError(null);
    }, 10000);
    return () => clearTimeout(timer);
  }, [last, error]);

  async function change(action: () => Promise<Mark | null>) {
    setPending(true);
    setError(null);
    setLast(null);
    try {
      setLast(await action());
    } catch (error) {
      setError(error instanceof ApiRequestError && error.status === 409
        ? t("errors.staleMark") : t("errors.mark"));
    } finally {
      await reload();
    }
  }

  function mark(type: PrayerType, action: Mark["action"]) {
    return change(async () => {
      const { mark_id } = await markPrayer(type, action);
      return { id: mark_id, type, action };
    });
  }

  function row(type: PrayerType) {
    const name = t(`names.${type}`);
    const { completed, total_missed, remaining } = byType.get(type) ?? {
      completed: 0, total_missed: 0, remaining: 0,
    };
    return (
      <li key={type} ref={type === savedSafar ? savedRow : undefined} className={styles.row} aria-label={name}>
        <button
          type="button"
          className={styles.edit}
          aria-label={t("editPrayer", { name })}
          onClick={() => onEdit(type)}
          disabled={pending}
        >
          <span className={styles.name}>
            {name}
            <svg aria-hidden="true" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
              <path d="m15 5 4 4M4 20l5-1L21 7a3 3 0 0 0-4-4L5 15z" />
            </svg>
          </span>
          <span>{t("completed")} <b>{completed}</b></span>
          <span>{t("totalMissed")} <b>{total_missed}</b></span>
        </button>
        <div className={styles.remaining} aria-live="polite" aria-atomic="true">
          {t("remaining")}
          <strong>{remaining}</strong>
        </div>
        <div className={styles.actions}>
          <button
            type="button"
            className={styles.complete}
            disabled={pending || remaining === 0}
            onClick={() => mark(type, "complete")}
            aria-label={t("completePrayer", { name })}
          >
            <svg aria-hidden="true" width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.4">
              <path d="m5 12 4.5 4.5L19 7" />
            </svg>
            {t("complete")}
          </button>
          <button
            type="button"
            className={styles.miss}
            disabled={pending}
            onClick={() => mark(type, "miss")}
            aria-label={t("addMissedPrayer", { name })}
          >
            <svg aria-hidden="true" width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeLinecap="round" strokeWidth="2.2">
              <path d="M12 5v14M5 12h14" />
            </svg>
            {t("miss")}
          </button>
        </div>
      </li>
    );
  }

  return (
    <div className={styles.tracker} aria-busy={pending}>
      <ul className={styles.list}>{regular.map(row)}</ul>
      <details className="mt-1" open={safarOpen} onToggle={(event) => setSafarOpen(event.currentTarget.open)}>
        <summary className="cursor-pointer py-3 text-sm font-medium">{t("safar")}</summary>
        <ul className={styles.list}>{safar.map(row)}</ul>
      </details>
      <button
        disabled={pending}
        className="min-h-11 cursor-pointer text-xs text-muted hover:underline"
        onClick={() => {
          if (window.confirm(t("resetConfirm", {
            missed: prayers.reduce((sum, p) => sum + p.total_missed, 0),
            completed: prayers.reduce((sum, p) => sum + p.completed, 0),
          }))) {
            void change(async () => { await resetPrayers(prayers); return null; });
          }
        }}
      >
        {t("resetButton")}
      </button>
      {error && <p role="alert" className={styles.notice}>{error}</p>}
      {last && (
        <div className={styles.notice} role="status">
          <span>{t(last.action === "complete" ? "markedComplete" : "markedMissed", { name: t(`names.${last.type}`) })}</span>
          <button
            type="button"
            disabled={pending}
            className="min-h-11 cursor-pointer px-2 font-medium underline underline-offset-4"
            onClick={() => change(async () => { await undoPrayerMark(last.type, last.id); return null; })}
          >
            {t("undo")}
          </button>
        </div>
      )}
    </div>
  );
}
