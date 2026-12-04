"use client";

import { useEffect, useState } from "react";

import { useRouter } from "@/i18n/navigation";
import { ApiRequestError } from "./api-client";
import { fetchProfile, type Profile } from "./profile";

type State =
  | { status: "loading"; profile: null }
  | { status: "ready"; profile: Profile }
  | { status: "unauthenticated"; profile: null }
  | { status: "error"; profile: null };

export function useProfile(): State {
  const router = useRouter();
  const [state, setState] = useState<State>({ status: "loading", profile: null });

  useEffect(() => {
    let cancelled = false;

    fetchProfile()
      .then((profile) => {
        if (!cancelled) setState({ status: "ready", profile });
      })
      .catch((error) => {
        if (cancelled) return;
        if (error instanceof ApiRequestError && error.status === 401) {
          setState({ status: "unauthenticated", profile: null });
          router.push("/login");
        } else {
          setState({ status: "error", profile: null });
        }
      });

    return () => {
      cancelled = true;
    };
  }, [router]);

  return state;
}
