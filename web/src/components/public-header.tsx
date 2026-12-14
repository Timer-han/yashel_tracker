"use client";

import { useTranslations } from "next-intl";

import { LanguageSwitcher } from "@/components/language-switcher";
import { ThemeToggle } from "@/components/theme-toggle";
import { Link } from "@/i18n/navigation";

export function PublicHeader() {
  const t = useTranslations("common");

  return (
    <header className="absolute inset-x-0 top-0 z-20 flex items-center justify-between px-6 py-4">
      <Link href="/" className="text-gradient-brand text-sm font-semibold">
        {t("appName")}
      </Link>
      <div className="flex items-center gap-2">
        <Link href="/updates" className="rounded-md px-2 py-1.5 text-sm text-muted hover:text-foreground">
          {t("updates")}
        </Link>
        <LanguageSwitcher />
        <ThemeToggle />
      </div>
    </header>
  );
}
