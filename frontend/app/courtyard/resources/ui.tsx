"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { PageSkeleton } from "@/components/Skeleton";
import { useLocale } from "@/lib/useLocale";

export default function ResourcesPage() {
  const { t } = useLocale();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .resources()
      .then(setData)
      .catch(() => undefined)
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <PageSkeleton />;

  return (
    <main className="mx-auto max-w-3xl p-8">
      <Link href="/courtyard" className="text-sm text-leaf/60">
        {t.back}
      </Link>
      <h1 className="font-display mt-4 text-4xl">{t.helpTitle}</h1>
      <p className="mt-2 text-leaf/70">
        {t.helpIntro}
      </p>
      <ul className="mt-8 space-y-4">
        {(data?.resources || []).map((item: any) => (
          <li key={item.id} className="leaf-card p-5">
            <h2 className="font-display text-2xl">{item.name}</h2>
            <p>{item.description}</p>
            <p className="mt-2">{(item.phones || []).join(" · ")}</p>
          </li>
        ))}
      </ul>
    </main>
  );
}
