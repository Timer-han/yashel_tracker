"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ApiRequestError } from "@/lib/api-client";
import { fetchFastingStatus, updateFastingCompleted, updateFastingMissed, type FastingStatus } from "@/lib/fasting";

export function FastingTrackingWidget({ refreshKey, onChange }: { refreshKey: number; onChange?:()=>void }) {
  const t = useTranslations("fasting");
  const [status, setStatus] = useState<FastingStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  useEffect(() => {
    let ignore = false;
    fetchFastingStatus().then((data) => {
      if (!ignore) {
        setStatus(data);
        setError(null);
      }
    }).catch(() => {
      if (!ignore) setError(t("errors.load"));
    });
    return () => {
      ignore = true;
    };
  }, [refreshKey, t]);

  async function mark(action: "missed" | "completed") {
    setPending(true);
    setError(null);
    try {
      setStatus(await (action === "missed" ? updateFastingMissed(1) : updateFastingCompleted(1)));
      onChange?.();
    } catch (error) {
      if (error instanceof ApiRequestError && error.status === 409) {
        setError(t("errors.changed"));
        try {
          setStatus(await fetchFastingStatus());
        } catch {
          setError(t("errors.load"));
        }
      } else {
        setError(t("errors.save"));
      }
    } finally {
      setPending(false);
    }
  }

  if (!status) {
    return error ? <p role="alert">{error}</p> : null;
  }

  return (
    <Card>
      <h2 className="text-lg font-medium text-foreground">{t("trackingTitle")}</h2>
      <div className="mt-3 grid grid-cols-3 gap-3 text-center">
        <div>
          <p className="text-2xl font-semibold text-foreground">{status.fasting_missed_days}</p>
          <p className="text-xs text-muted">{t("missedLabel")}</p>
        </div>
        <div>
          <p className="text-2xl font-semibold text-foreground">{status.fasting_completed_days}</p>
          <p className="text-xs text-muted">{t("completedLabel")}</p>
        </div>
        <div>
          <p className="text-2xl font-semibold text-primary-300">{status.fasting_remaining_days}</p>
          <p className="text-xs text-muted">{t("remainingLabel")}</p>
        </div>
      </div>
      <div className="mt-4 flex gap-2">
        <Button
          variant="secondary"
          className="min-w-0 flex-1 px-1!"
          disabled={pending}
          onClick={() => mark("missed")}
        >
          {t("markMissed")}
        </Button>
        <Button
          className="min-w-0 flex-1 px-1!"
          disabled={pending || status.fasting_remaining_days === 0}
          onClick={() => mark("completed")}
        >
          {t("markCompleted")}
        </Button>
      </div>
      {error && <p role="alert" className="mt-3 text-sm">{error}</p>}
    </Card>
  );
}
