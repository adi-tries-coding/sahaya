"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { LanguageSelect } from "@/components/LanguageSelect";
import { ScriptRiver } from "@/components/ScriptRiver";
import { useLocale } from "@/lib/useLocale";

export default function SignupPage() {
  const router = useRouter();
  const { locale, setLocale, t } = useLocale();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      await api.signup(email.trim(), password, locale);
      router.replace("/courtyard");
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : t.signup);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="relative min-h-screen overflow-hidden">
      <ScriptRiver />
      <div className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-6">
      <Link href="/" className="focus-ring mb-10 block">
        <p className="text-wick tracking-[0.35em] text-xs uppercase">{t.openSource}</p>
        <p className="font-display mt-3 text-5xl">{t.product}</p>
        <p className="mt-2 font-display text-lg italic text-leaf/70">{t.tagline}</p>
      </Link>
      <h1 className="font-display text-3xl">{t.signup}</h1>
      <p className="mt-2 text-leaf/70">{t.stayLocal}</p>
      <form onSubmit={onSubmit} className="mt-8 space-y-4">
        <label className="block text-sm">
          {t.email}
          <input
            className="mt-1 w-full bg-verandah p-3 text-leaf focus-ring"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </label>
        <label className="block text-sm">
          {t.password}
          <input
            className="mt-1 w-full bg-verandah p-3 text-leaf focus-ring"
            type="password"
            autoComplete="new-password"
            minLength={8}
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </label>
        <label className="block text-sm">
          {t.preferredLanguage}
          <LanguageSelect
            value={locale}
            onChange={setLocale}
            className="mt-1 w-full bg-verandah p-3 text-leaf focus-ring"
          />
        </label>
        {error ? <p className="text-madder">{error}</p> : null}
        <button className="leaf-card focus-ring w-full py-3 font-bold" type="submit" disabled={busy}>
          {busy ? t.creatingAccount : t.enter}
        </button>
      </form>
      <p className="mt-6 text-sm text-leaf/55">
        {t.alreadyHave}{" "}
        <Link href="/login" className="text-leaf underline decoration-wick/50 underline-offset-4">
          {t.login}
        </Link>
      </p>
      </div>
    </main>
  );
}
