"use client";

import { useEffect, useRef } from "react";

import { useRouter } from "@/i18n/navigation";
import { loginWithTelegramWidget, type TelegramWidgetPayload } from "@/lib/auth";

declare global {
  interface Window {
    onTelegramAuth?: (user: TelegramWidgetPayload) => void;
  }
}

export function TelegramLoginWidget({ onError }: { onError: (key: string) => void }) {
  const containerRef = useRef<HTMLDivElement>(null);
  const router = useRouter();
  const botUsername = process.env.NEXT_PUBLIC_TELEGRAM_BOT_USERNAME;

  useEffect(() => {
    if (!botUsername || !containerRef.current) {
      return;
    }

    window.onTelegramAuth = async (user) => {
      try {
        const authUser = await loginWithTelegramWidget(user);
        router.push(authUser.is_registered ? "/dashboard" : "/onboarding");
      } catch {
        onError("invalid_telegram_signature");
      }
    };

    const script = document.createElement("script");
    script.src = "https://telegram.org/js/telegram-widget.js?22";
    script.async = true;
    script.setAttribute("data-telegram-login", botUsername);
    script.setAttribute("data-size", "large");
    script.setAttribute("data-radius", "10");
    script.setAttribute("data-onauth", "onTelegramAuth(user)");
    script.setAttribute("data-request-access", "write");
    containerRef.current.appendChild(script);

    return () => {
      window.onTelegramAuth = undefined;
    };
  }, [botUsername, onError, router]);

  if (!botUsername) {
    // NEXT_PUBLIC_TELEGRAM_BOT_USERNAME isn't set (e.g. local dev without a public bot) --
    // hide the widget rather than render Telegram's script against an empty username.
    return null;
  }

  return <div ref={containerRef} />;
}
