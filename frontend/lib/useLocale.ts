"use client";

import { useEffect, useState } from "react";
import { copy } from "@/lib/i18n";
import { isLocale, type Locale } from "@/lib/languages";

const KEY = "sahaya_locale";
const RTL = new Set(["ur", "sd", "ks"]);

export function readStoredLocale(): Locale | null {
  if (typeof window === "undefined") return null;
  const stored = window.localStorage.getItem(KEY);
  return stored && isLocale(stored) ? stored : null;
}

export function useLocale(fallback?: string) {
  const [locale, setLocaleState] = useState<Locale>("en");

  useEffect(() => {
    const stored = readStoredLocale();
    if (stored) {
      setLocaleState(stored);
      return;
    }
    if (fallback && isLocale(fallback)) setLocaleState(fallback);
  }, [fallback]);

  useEffect(() => {
    document.documentElement.lang = locale;
    document.documentElement.dir = RTL.has(locale) ? "rtl" : "ltr";
  }, [locale]);

  function setLocale(code: string) {
    if (!isLocale(code)) return;
    window.localStorage.setItem(KEY, code);
    setLocaleState(code);
  }

  return { locale, setLocale, t: copy(locale) };
}
