"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { MoodChart } from "@/components/MoodChart";
import { PageSkeleton } from "@/components/Skeleton";
import { ScriptRiver } from "@/components/ScriptRiver";
import { useLocale } from "@/lib/useLocale";

type Mood = { id: string; mood: number; stress: number; sleep_hours: number; energy: number; created_at: string };

export default function MoodPage() {
  const { t } = useLocale();
  const [rows, setRows] = useState<Mood[]>([]);
  const [mood, setMood] = useState(5);
  const [stress, setStress] = useState(5);
  const [sleep, setSleep] = useState(7);
  const [energy, setEnergy] = useState(5);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  async function refresh() {
    const data: any = await api.moodList();
    setRows(Array.isArray(data) ? data : data?.items || []);
  }

  useEffect(() => {
    refresh()
      .catch(() => undefined)
      .finally(() => setLoading(false));
  }, []);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    try {
      await api.moodCreate({ mood, stress, sleep_hours: sleep, energy, notes: "" });
      await refresh();
    } finally {
      setBusy(false);
    }
  }

  if (loading) return <PageSkeleton />;

  return (
    <main className="relative min-h-screen">
      <div className="pointer-events-none absolute inset-x-0 top-4 overflow-hidden px-8">
        <ScriptRiver direction="horizontal" />
      </div>
      <div className="mx-auto max-w-3xl p-8 pt-16">
      <Link href="/courtyard" className="text-sm text-leaf/60">
        {t.back}
      </Link>
      <h1 className="font-display mt-4 text-4xl">{t.moodTitle}</h1>
      <p className="mt-2 text-leaf/70">{t.moodHelp}</p>
      <form onSubmit={onSubmit} className="leaf-card mt-6 grid gap-4 p-6 md:grid-cols-2">
        <label>
          {t.moodLabel}
          <input className="mt-1 w-full p-2" type="number" min={1} max={10} value={mood} onChange={(e) => setMood(Number(e.target.value))} />
        </label>
        <label>
          {t.stressLabel}
          <input className="mt-1 w-full p-2" type="number" min={1} max={10} value={stress} onChange={(e) => setStress(Number(e.target.value))} />
        </label>
        <label>
          {t.sleepLabel}
          <input className="mt-1 w-full p-2" type="number" min={0} max={24} step={0.5} value={sleep} onChange={(e) => setSleep(Number(e.target.value))} />
        </label>
        <label>
          {t.energyLabel}
          <input className="mt-1 w-full p-2" type="number" min={1} max={10} value={energy} onChange={(e) => setEnergy(Number(e.target.value))} />
        </label>
        <button className="bg-grove px-4 py-2 text-leaf md:col-span-2" type="submit" disabled={busy}>
          {busy ? t.saving : t.saveCheckin}
        </button>
      </form>
      <MoodChart
        rows={rows}
        title={t.weekTitle}
        empty={t.weekEmpty}
        caption={t.weekCaption}
        moodLegend={t.moodLine}
        stressLegend={t.stressLine}
      />
      </div>
    </main>
  );
}
