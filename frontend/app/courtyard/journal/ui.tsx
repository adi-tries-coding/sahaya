"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { PageSkeleton } from "@/components/Skeleton";
import { useLocale } from "@/lib/useLocale";

type Entry = { id: string; title: string; body: string; mood?: number | null };

export default function JournalPage() {
  const { t } = useLocale();
  const [entries, setEntries] = useState<Entry[]>([]);
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [loading, setLoading] = useState(true);

  async function refresh() {
    const data: any = await api.journalList();
    setEntries(Array.isArray(data) ? data : data?.items || []);
  }

  useEffect(() => {
    refresh()
      .catch(() => undefined)
      .finally(() => setLoading(false));
  }, []);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    await api.journalCreate(title, body);
    setTitle("");
    setBody("");
    await refresh();
  }

  if (loading) return <PageSkeleton />;

  return (
    <main className="mx-auto max-w-3xl p-8">
      <Link href="/courtyard" className="text-sm text-leaf/60">
        {t.back}
      </Link>
      <h1 className="font-display mt-4 text-4xl">{t.journalTitle}</h1>
      <form onSubmit={onSubmit} className="mt-6 space-y-3">
        <input className="w-full bg-verandah p-3" placeholder={t.journalTitlePh} value={title} onChange={(e) => setTitle(e.target.value)} />
        <textarea className="h-40 w-full bg-verandah p-3" placeholder={t.journalBodyPh} value={body} onChange={(e) => setBody(e.target.value)} />
        <button className="leaf-card px-4 py-2" type="submit">
          {t.saveEntry}
        </button>
      </form>
      <ul className="mt-8 space-y-4">
        {entries.map((entry) => (
          <li key={entry.id} className="leaf-card p-4">
            <div className="flex justify-between">
              <strong>{entry.title}</strong>
              <button
                onClick={async () => {
                  await api.journalDelete(entry.id);
                  await refresh();
                }}
              >
                {t.deleteEntry}
              </button>
            </div>
            <p className="mt-2 whitespace-pre-wrap">{entry.body}</p>
          </li>
        ))}
      </ul>
    </main>
  );
}
