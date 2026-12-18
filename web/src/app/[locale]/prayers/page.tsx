"use client";

import { AccountLoadError } from "@/components/account-load-error";
import { AppNav } from "@/components/app-nav";
import { PrayerSection } from "@/components/prayer-section";
import { useProfile } from "@/lib/use-profile";

export default function PrayersPage() {
  const state = useProfile();

  if (state.status === "error") return <AccountLoadError />;

  if (state.status !== "ready") {
    return null;
  }

  return (
    <>
      <AppNav />
      <main className="mx-auto max-w-2xl px-3 py-3 max-[350px]:px-1.5 sm:px-6 sm:py-6">
        <PrayerSection gender={state.profile.gender} standalone />
      </main>
    </>
  );
}
