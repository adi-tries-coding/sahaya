"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { ScriptRiver } from "@/components/ScriptRiver";
import { LanguageSelect } from "@/components/LanguageSelect";
import { useLocale } from "@/lib/useLocale";

export default function LoginPage() {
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
      await api.login(email.trim(), password);
      router.replace("/courtyard");
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : t.login);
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
      <h1 className="font-display text-3xl">{t.login}</h1>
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
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </label>
        <label className="block text-sm">
          {t.language}
          <LanguageSelect
            value={locale}
            onChange={setLocale}
            className="mt-1 w-full bg-verandah p-3 text-leaf focus-ring"
          />
        </label>
        {error ? <p className="text-madder">{error}</p> : null}
        <button className="leaf-card focus-ring w-full py-3 font-bold" type="submit" disabled={busy}>
          {busy ? t.signingIn : t.continueBtn}
        </button>
      </form>
      <p className="mt-6 text-sm text-leaf/55">
        {t.newHere}{" "}
        <Link href="/signup" className="text-leaf underline decoration-wick/50 underline-offset-4">
          {t.signup}
        </Link>
      </p>
      </div>
    </main>
  );
}
