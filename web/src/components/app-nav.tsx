"use client";

import { useTranslations } from "next-intl";

import { LanguageSwitcher } from "@/components/language-switcher";
import { ThemeToggle } from "@/components/theme-toggle";
import { Link, usePathname, useRouter } from "@/i18n/navigation";
import { logout } from "@/lib/auth";
import { useCurrentUser } from "@/lib/use-current-user";

const LINKS = [
  { href: "/dashboard", key: "dashboard" },
  { href: "/statistics", key: "statistics" },
  { href: "/settings", key: "settings" },
] as const;

export function AppNav({ initialRole = null }: { initialRole?: string | null }) {
  const t = useTranslations("nav");
  const tCommon = useTranslations("common");
  const pathname = usePathname();
  const router = useRouter();
  const state = useCurrentUser();

  const role = state.status === "loading" ? initialRole : state.user?.role;
  const links = [
    ...LINKS,
    ...(role === "moderator" || role === "admin"
      ? [{ href: "/moderator", key: "moderator" } as const]
      : []),
    ...(role === "admin" ? [{ href: "/admin", key: "admin" } as const] : []),
    { href: "/updates", key: "updates" } as const,
  ];

  return (
    <header className="border-b border-border">
      <nav className="mx-auto flex max-w-4xl flex-wrap items-center gap-1 px-4 py-3">
        <span className="text-gradient-brand mr-4 text-sm font-semibold">
          {tCommon("appName")}
        </span>
        {links.map(({ href, key }) => {
          const active = pathname === href;
          return (
            <Link
              key={href}
              href={href}
              aria-current={active ? "page" : undefined}
              className={`rounded-md px-3 py-1.5 text-sm transition-all duration-200 ${
                active
                  ? "bg-primary-900/60 text-primary-300"
                  : "text-muted hover:text-foreground hover:bg-surface-raised"
              }`}
            >
              {key === "updates" ? tCommon(key) : t(key)}
            </Link>
          );
        })}
        <div className="ml-auto flex items-center gap-2">
          <LanguageSwitcher />
          <ThemeToggle />
          <button
            onClick={async () => {
              await logout();
              router.replace({ pathname: "/login", query: { manual: "1" } });
            }}
            className="rounded-md px-3 py-1.5 text-sm text-muted transition-colors hover:text-foreground cursor-pointer"
          >
            {t("logout")}
          </button>
        </div>
      </nav>
    </header>
  );
}
