"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";

import { AccountLoadError } from "@/components/account-load-error";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { useRouter } from "@/i18n/navigation";
import { calculateLunarAdultDate, completeRegistration, lunarAgeYears } from "@/lib/profile";
import { useCurrentUser } from "@/lib/use-current-user";

type Gender = "male" | "female";

const TOTAL_STEPS = 3;

export default function OnboardingPage() {
  const t = useTranslations("onboarding");
  const tCommon = useTranslations("common");
  const router = useRouter();
  const state = useCurrentUser();

  const [step, setStep] = useState(1);
  const [gender, setGender] = useState<Gender | null>(null);
  const [birthDate, setBirthDate] = useState("");
  const [city, setCity] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (state.status === "error") return <AccountLoadError />;

  if (state.status !== "authenticated") {
    return null;
  }

  if (state.user.is_registered) {
    router.push("/dashboard");
    return null;
  }

  async function handleSubmit() {
    if (!gender) return;
    setSubmitting(true);
    setError(null);

    try {
      const adultDate = calculateLunarAdultDate(birthDate, gender);
      await completeRegistration({
        gender,
        birth_date: birthDate,
        city: city || undefined,
        adult_date: adultDate,
      });
      router.push("/dashboard");
    } catch {
      setError(t("errors.generic"));
      setSubmitting(false);
    }
  }

  function goToBirthDateStep() {
    if (!gender) return;
    setStep(2);
  }

  function goToCityStep() {
    if (!birthDate) return;
    const age = lunarAgeYears(birthDate);
    if (age < 8 || age > 100) {
      setError(t("birthDateError"));
      return;
    }
    setError(null);
    setStep(3);
  }

  return (
    <main className="flex min-h-screen items-center justify-center px-6 py-16">
      <Card className="w-full max-w-md">
        <p className="text-xs tracking-wide text-muted uppercase">
          {t("stepOf", { current: step, total: TOTAL_STEPS })}
        </p>
        <h1 className="mt-1 text-2xl font-semibold text-foreground">{t("title")}</h1>

        {step === 1 && (
          <div className="mt-6">
            <h2 className="text-sm font-medium text-foreground">{t("genderTitle")}</h2>
            <p className="mt-1 text-xs text-muted">{t("genderHint")}</p>
            <div className="mt-4 flex gap-3">
              <Button
                variant={gender === "male" ? "primary" : "secondary"}
                className="flex-1"
                onClick={() => setGender("male")}
              >
                {tCommon("male")}
              </Button>
              <Button
                variant={gender === "female" ? "primary" : "secondary"}
                className="flex-1"
                onClick={() => setGender("female")}
              >
                {tCommon("female")}
              </Button>
            </div>
            <Button className="mt-6 w-full" disabled={!gender} onClick={goToBirthDateStep}>
              {t("next")}
            </Button>
          </div>
        )}

        {step === 2 && (
          <div className="mt-6">
            <label className="text-sm font-medium text-foreground" htmlFor="birth-date">
              {t("birthDateLabel")}
            </label>
            <input
              id="birth-date"
              type="date"
              value={birthDate}
              onChange={(event) => setBirthDate(event.target.value)}
              max={new Date().toISOString().slice(0, 10)}
              className="mt-2 w-full rounded-lg border border-border bg-surface-raised px-3 py-2 text-foreground outline-none focus:border-primary-500"
            />
            {error && <p className="mt-2 text-sm text-red-400">{error}</p>}
            <div className="mt-6 flex gap-3">
              <Button variant="secondary" className="flex-1" onClick={() => setStep(1)}>
                {t("back")}
              </Button>
              <Button className="flex-1" disabled={!birthDate} onClick={goToCityStep}>
                {t("next")}
              </Button>
            </div>
          </div>
        )}

        {step === 3 && (
          <div className="mt-6">
            <label className="text-sm font-medium text-foreground" htmlFor="city">
              {t("cityLabel")}
            </label>
            <input
              id="city"
              value={city}
              onChange={(event) => setCity(event.target.value)}
              placeholder={t("cityPlaceholder")}
              className="mt-2 w-full rounded-lg border border-border bg-surface-raised px-3 py-2 text-foreground outline-none focus:border-primary-500"
            />
            <p className="mt-1 text-xs text-muted">{t("cityOptionalHint")}</p>
            {error && <p className="mt-2 text-sm text-red-400">{error}</p>}
            <div className="mt-6 flex gap-3">
              <Button variant="secondary" className="flex-1" onClick={() => setStep(2)}>
                {t("back")}
              </Button>
              <Button className="flex-1" disabled={submitting} onClick={handleSubmit}>
                {t("submit")}
              </Button>
            </div>
          </div>
        )}
      </Card>
    </main>
  );
}
