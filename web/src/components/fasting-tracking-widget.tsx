"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { fetchFastingStatus, updateFastingCompleted, type FastingStatus } from "@/lib/fasting";

export function FastingTrackingWidget({ refreshKey }: { refreshKey: number }) {
  const t = useTranslations("fasting");
  const [status, setStatus] = useState<FastingStatus | null>(null);
  const [pending, setPending] = useState(false);

  useEffect(() => {
    let ignore = false;
    fetchFastingStatus().then((data) => {
      if (!ignore) setStatus(data);
    });
    return () => {
      ignore = true;
    };
  }, [refreshKey]);

  async function adjustCompleted(delta: number) {
    setPending(true);
    try {
      setStatus(await updateFastingCompleted(delta));
    } finally {
      setPending(false);
    }
  }

  if (!status) {
    return null;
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
          className="flex-1"
          disabled={pending || status.fasting_completed_days === 0}
          onClick={() => adjustCompleted(-1)}
        >
          {t("removeOne")}
        </Button>
        <Button
          className="flex-1"
          disabled={pending || status.fasting_remaining_days === 0}
          onClick={() => adjustCompleted(1)}
        >
          {t("addOne")}
        </Button>
      </div>
    </Card>
  );
}
