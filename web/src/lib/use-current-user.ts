"use client";

import { useEffect, useState } from "react";

import { useRouter } from "@/i18n/navigation";
import { ApiRequestError } from "./api-client";
import { fetchCurrentUser, type AuthUser } from "./auth";

type State =
  | { status: "loading"; user: null }
  | { status: "authenticated"; user: AuthUser }
  | { status: "unauthenticated"; user: null }
  | { status: "error"; user: null };

/** Client-side auth guard: fetches /api/auth/me and redirects to /login on 401. */
export function useCurrentUser(): State {
  const router = useRouter();
  const [state, setState] = useState<State>({ status: "loading", user: null });

  useEffect(() => {
    let cancelled = false;

    fetchCurrentUser()
      .then((user) => {
        if (!cancelled) setState({ status: "authenticated", user });
      })
      .catch((error) => {
        if (cancelled) return;
        if (error instanceof ApiRequestError && error.status === 401) {
          setState({ status: "unauthenticated", user: null });
          router.push("/login");
        } else {
          setState({ status: "error", user: null });
        }
      });

    return () => {
      cancelled = true;
    };
  }, [router]);

  return state;
}
