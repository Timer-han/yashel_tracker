import type { Metadata } from "next";
import { cookies } from "next/headers";
import { hasLocale } from "next-intl";
import { getFormatter, getTranslations } from "next-intl/server";
import { notFound } from "next/navigation";

import { AppNav } from "@/components/app-nav";
import { PublicHeader } from "@/components/public-header";
import { routing } from "@/i18n/routing";
import { SESSION_COOKIE_NAME, type AuthUser } from "@/lib/auth";
import releaseNotes from "@/lib/release-notes.json";

type Props = { params: Promise<{ locale: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "common" });

  return { title: `${t("updates")} · ${t("appName")}` };
}

const commitsByYear = Map.groupBy(releaseNotes, ({ date }) => date.slice(0, 4));
const commitUrl = "https://github.com/Timer-han/yashel_tracker/commit/";

async function getViewerRole(): Promise<AuthUser["role"] | null> {
  const session = (await cookies()).get(SESSION_COOKIE_NAME)?.value;
  if (!session) return null;

  const apiUrl = process.env.API_INTERNAL_URL || "http://localhost:8000";
  try {
    const response = await fetch(`${apiUrl}/api/auth/me`, {
      headers: { Cookie: `${SESSION_COOKIE_NAME}=${encodeURIComponent(session)}` },
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(3000),
    });
    if (!response.ok) return null;
    const user = (await response.json()) as AuthUser;
    return user.role;
  } catch {
    return null;
  }
}

export default async function UpdatesPage({ params }: Props) {
  const { locale } = await params;
  if (!hasLocale(routing.locales, locale)) {
    notFound();
  }

  const [t, format, role] = await Promise.all([
    getTranslations({ locale, namespace: "common" }),
    getFormatter({ locale }),
    getViewerRole(),
  ]);

  return (
    <>
      {role ? <AppNav initialRole={role} /> : <PublicHeader />}
      <main className={`mx-auto max-w-3xl px-6 pb-16 ${role ? "pt-10" : "pt-28 sm:pt-32"}`}>
        <h1 className="text-gradient-brand text-4xl font-bold sm:text-5xl">
          {t("updates")}
        </h1>
        {[...commitsByYear].map(([year, commits]) => (
          <section key={year} aria-labelledby={`updates-${year}`} className="mt-10">
            <h2 id={`updates-${year}`} className="mb-4 text-xl font-semibold">
              {year}
            </h2>
            <ol className="divide-y divide-border rounded-2xl border border-border bg-surface">
              {commits.map(({ commit, date, details, ...title }) => (
                <li key={`${date}-${title.en}`} className="px-5 py-4 sm:grid sm:grid-cols-[8rem_1fr] sm:gap-4">
                  <time dateTime={date} className="text-sm text-muted">
                    {format.dateTime(new Date(date), {
                      month: "long",
                      day: "numeric",
                      timeZone: "UTC",
                    })}
                  </time>
                  <details className="group mt-1 min-w-0 sm:mt-0">
                    <summary className="flex cursor-pointer list-none items-baseline justify-between gap-3 rounded-sm font-medium hover:text-gold-500 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-gold-500 [&::-webkit-details-marker]:hidden">
                      {title[locale]}
                      <span
                        aria-hidden="true"
                        className="relative -top-0.5 size-2 shrink-0 rotate-45 border-b border-r border-current text-muted motion-safe:transition-transform group-open:rotate-[225deg]"
                      />
                    </summary>
                    <p className="mt-2 pr-4 text-sm leading-relaxed text-muted">
                      {details[locale]}
                    </p>
                    {role === "admin" && (
                      <a
                        href={`${commitUrl}${commit}`}
                        className="mt-2 inline-block font-mono text-xs text-muted underline decoration-border underline-offset-4 hover:text-foreground"
                      >
                        GitHub · {commit.slice(0, 7)}
                      </a>
                    )}
                  </details>
                </li>
              ))}
            </ol>
          </section>
        ))}
      </main>
    </>
  );
}
