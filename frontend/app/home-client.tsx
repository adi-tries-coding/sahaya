"use client";

import Link from "next/link";
import { ScriptRiver } from "@/components/ScriptRiver";
import { LanguageSelect } from "@/components/LanguageSelect";
import { useLocale } from "@/lib/useLocale";

export default function HomePage() {
  const { locale, setLocale, t } = useLocale();

  return (
    <main className="relative min-h-screen overflow-hidden px-6 py-10 md:px-16">
      <ScriptRiver />
      <div className="mx-auto max-w-3xl pt-10">
        <p className="text-wick tracking-[0.35em] text-xs uppercase">{t.openSource}</p>
        <h1 className="font-display mt-6 text-5xl leading-tight md:text-7xl">{t.product}</h1>
        <p className="mt-4 font-display text-2xl italic text-leaf/80">{t.tagline}</p>
        <p className="mt-6 max-w-xl text-lg text-leaf/80">{t.subtitle}</p>
        <label className="mt-8 block max-w-sm text-xs uppercase tracking-widest text-leaf/50">
          {t.language}
          <LanguageSelect value={locale} onChange={setLocale} />
        </label>
        <div className="mt-10 flex flex-wrap gap-4">
          <Link href="/signup" className="leaf-card focus-ring px-6 py-3 font-bold">
            {t.signup}
          </Link>
          <Link href="/login" className="focus-ring border border-leaf/30 px-6 py-3">
            {t.login}
          </Link>
        </div>
        <p className="mt-16 max-w-xl text-sm text-leaf/60">{t.disclaimer}</p>
      </div>
    </main>
  );
}
