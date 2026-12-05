"use client";

import Script from "next/script";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";

import { useRouter } from "@/i18n/navigation";
import { loginWithTelegramMiniApp } from "@/lib/auth";

declare global {
  interface Window {
    Telegram?: { WebApp?: { initData: string; ready: () => void } };
  }
}

export function TelegramMiniAppLogin() {
  const t = useTranslations("login");
  const router = useRouter();
  const [initData, setInitData] = useState("");
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!initData) return;

    const request = new AbortController();
    loginWithTelegramMiniApp(initData, request.signal)
      .then((user) => {
        if (!request.signal.aborted) router.replace(user.is_registered ? "/dashboard" : "/onboarding");
      })
      .catch(() => {
        if (!request.signal.aborted) setFailed(true);
      });

    return () => request.abort();
  }, [initData, router]);

  return (
    <>
      <Script
        src="https://telegram.org/js/telegram-web-app.js"
        onReady={() => {
          const webApp = window.Telegram?.WebApp;
          if (!webApp?.initData) return;
          webApp.ready();
          setInitData(webApp.initData);
        }}
      />
      {failed ? (
        <p role="alert" className="text-sm text-red-400">{t("miniAppLoginFailed")}</p>
      ) : initData ? (
        <p role="status" className="text-sm text-muted">{t("miniAppSigningIn")}</p>
      ) : null}
    </>
  );
}
