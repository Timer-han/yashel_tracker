"use client";

import { useEffect, useRef } from "react";

import { useRouter } from "@/i18n/navigation";
import { ApiRequestError } from "@/lib/api-client";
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
    const container = containerRef.current;
    if (!botUsername || !container) {
      return;
    }

    let active = true;
    const handleAuth = async (user: TelegramWidgetPayload) => {
      try {
        const authUser = await loginWithTelegramWidget(user);
        if (active) router.push(authUser.is_registered ? "/dashboard" : "/onboarding");
      } catch (error) {
        if (active) {
          onError(error instanceof ApiRequestError && error.detail === "invalid_telegram_signature"
            ? "invalid_telegram_signature"
            : "generic");
        }
      }
    };
    window.onTelegramAuth = handleAuth;

    const script = document.createElement("script");
    script.src = "https://telegram.org/js/telegram-widget.js?22";
    script.async = true;
    script.setAttribute("data-telegram-login", botUsername);
    script.setAttribute("data-size", "large");
    script.setAttribute("data-radius", "10");
    script.setAttribute("data-onauth", "onTelegramAuth(user)");
    script.setAttribute("data-request-access", "write");
    script.onerror = () => {
      if (active) onError("generic");
    };
    container.appendChild(script);

    return () => {
      active = false;
      script.onerror = null;
      container.replaceChildren();
      if (window.onTelegramAuth === handleAuth) window.onTelegramAuth = undefined;
    };
  }, [botUsername, onError, router]);

  if (!botUsername) {
    // NEXT_PUBLIC_TELEGRAM_BOT_USERNAME isn't set (e.g. local dev without a public bot) --
    // hide the widget rather than render Telegram's script against an empty username.
    return null;
  }

  return <div ref={containerRef} />;
}
