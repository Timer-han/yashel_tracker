import { cookies } from "next/headers";
import { getTranslations } from "next-intl/server";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { PublicHeader } from "@/components/public-header";
import { TelegramMiniAppLogin } from "@/components/telegram-mini-app-login";
import { Link, redirect } from "@/i18n/navigation";
import { SESSION_COOKIE_NAME } from "@/lib/auth";

export default async function HomePage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;

  // Optimistic redirect: a present session cookie is enough to skip the
  // marketing page -- if it turns out to be invalid/expired, the dashboard's
  // own client-side check bounces back to /login anyway.
  const cookieStore = await cookies();
  if (cookieStore.get(SESSION_COOKIE_NAME)) {
    redirect({ href: "/dashboard", locale });
  }

  const t = await getTranslations("home");

  const features = [
    t("features.calculate"),
    t("features.track"),
    t("features.statistics"),
    t("features.sameAccount"),
  ];

  return (
    <>
      <PublicHeader />
      <main className="flex min-h-screen flex-col items-center justify-center gap-10 px-6 py-16">
        <div className="animate-fade-up max-w-xl text-center">
          <TelegramMiniAppLogin />
          <h1 className="text-gradient-brand text-4xl font-bold sm:text-5xl">
            {t("heroTitle")}
          </h1>
          <p className="mt-4 text-balance text-muted">{t("heroSubtitle")}</p>
          <Link href="/login">
            <Button className="mt-8">{t("ctaLogin")}</Button>
          </Link>
        </div>

        <Card
          className="animate-fade-up w-full max-w-xl hover:border-gold-600/50"
          style={{ animationDelay: "120ms" }}
        >
          <h2 className="mb-4 text-lg font-semibold text-foreground">{t("featuresTitle")}</h2>
          <ul className="space-y-2 text-sm text-muted">
            {features.map((feature) => (
              <li key={feature} className="flex gap-2">
                <span className="text-gold-500">●</span>
                {feature}
              </li>
            ))}
          </ul>
        </Card>
      </main>
    </>
  );
}
