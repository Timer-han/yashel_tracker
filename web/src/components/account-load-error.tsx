"use client";

import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";

export function AccountLoadError() {
  const t = useTranslations("common");

  return (
    <main className="mx-auto max-w-2xl space-y-4 px-6 py-12">
      <p role="alert" className="text-sm text-red-400">{t("errorGeneric")}</p>
      <Button type="button" variant="secondary" onClick={() => window.location.reload()}>
        {t("retry")}
      </Button>
    </main>
  );
}
