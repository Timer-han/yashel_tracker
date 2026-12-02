"use client";

import { useLocale } from "next-intl";

import { usePathname, useRouter } from "@/i18n/navigation";
import { routing } from "@/i18n/routing";
import { updateLanguage } from "@/lib/profile";

export function LanguageSwitcher({ className = "" }: { className?: string }) {
  const locale = useLocale();
  const pathname = usePathname();
  const router = useRouter();

  function handleChange(newLocale: string) {
    if (newLocale === locale) return;
    router.replace(pathname, { locale: newLocale });
    // Best-effort: persists the choice if logged in, silently ignored otherwise
    // (e.g. on the public landing page before the user has a session).
    updateLanguage(newLocale).catch(() => {});
  }

  return (
    <div
      className={`flex items-center gap-0.5 rounded-full border border-border p-0.5 text-[11px] font-medium ${className}`}
    >
      {routing.locales.map((l) => (
        <button
          key={l}
          type="button"
          onClick={() => handleChange(l)}
          className={`rounded-full px-2 py-1 transition-colors duration-200 cursor-pointer ${
            l === locale
              ? "bg-primary-700 text-white"
              : "text-muted hover:text-foreground"
          }`}
        >
          {l.toUpperCase()}
        </button>
      ))}
    </div>
  );
}
