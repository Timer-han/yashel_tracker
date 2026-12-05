"use client";

import { FormEvent, useState } from "react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { PublicHeader } from "@/components/public-header";
import { TelegramLoginWidget } from "@/components/telegram-login-widget";
import { TelegramMiniAppLogin } from "@/components/telegram-mini-app-login";
import { useRouter } from "@/i18n/navigation";
import { ApiRequestError } from "@/lib/api-client";
import { loginWithCode } from "@/lib/auth";

export function LoginForm({ autoLogin }: { autoLogin: boolean }) {
  const t = useTranslations("login");
  const router = useRouter();
  const [code, setCode] = useState("");
  const [errorKey, setErrorKey] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleCodeSubmit(event: FormEvent) {
    event.preventDefault();
    if (submitting || !/^\d{6}$/.test(code)) return;
    setSubmitting(true);
    setErrorKey(null);

    try {
      const user = await loginWithCode(code);
      router.push(user.is_registered ? "/dashboard" : "/onboarding");
    } catch (error) {
      if (error instanceof ApiRequestError && error.status === 429) {
        setErrorKey("too_many_weblogin_attempts");
      } else if (error instanceof ApiRequestError && error.detail === "invalid_or_expired_code") {
        setErrorKey("invalid_or_expired_code");
      } else {
        setErrorKey("generic");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <>
      <PublicHeader />
      <main className="flex min-h-screen items-center justify-center px-6 py-16">
        <Card className="animate-fade-up w-full max-w-md">
          <h1 className="text-2xl font-semibold text-foreground">{t("title")}</h1>
          <p className="mt-1 text-sm text-muted">{t("subtitle")}</p>
          {autoLogin && <TelegramMiniAppLogin />}

          <div className="mt-6 flex flex-col items-center gap-3">
            <p className="text-sm text-muted">{t("widgetHint")}</p>
            <TelegramLoginWidget onError={setErrorKey} />
          </div>

          <div className="my-6 flex items-center gap-3 text-xs tracking-wide text-muted uppercase">
            <span className="h-px flex-1 bg-border" />
            {t("or")}
            <span className="h-px flex-1 bg-border" />
          </div>

          <form onSubmit={handleCodeSubmit} className="space-y-3">
            <h2 className="text-sm font-medium text-foreground">{t("codeTitle")}</h2>
            <p className="text-xs text-muted">{t("codeHint")}</p>
            <input
              value={code}
              onChange={(event) => setCode(event.target.value.replace(/\D/g, "").slice(0, 6))}
              placeholder={t("codePlaceholder")}
              inputMode="numeric"
              autoComplete="one-time-code"
              aria-label={t("codePlaceholder")}
              className="w-full rounded-lg border border-border bg-surface-raised px-3 py-2 text-foreground outline-none focus:border-primary-500"
            />
            <Button
              type="submit"
              variant="secondary"
              className="w-full"
              disabled={submitting || code.length < 6}
            >
              {t("codeSubmit")}
            </Button>
          </form>

          {errorKey && <p role="alert" className="mt-4 text-sm text-red-400">{t(`errors.${errorKey}`)}</p>}
        </Card>
      </main>
    </>
  );
}
