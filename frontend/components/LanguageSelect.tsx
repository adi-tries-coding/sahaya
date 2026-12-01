"use client";

import { LANGUAGES } from "@/lib/languages";

export function LanguageSelect({
  value,
  onChange,
  className = "mt-2 w-full bg-verandah p-2",
}: {
  value: string;
  onChange: (code: string) => void;
  className?: string;
}) {
  return (
    <select className={className} value={value} onChange={(event) => onChange(event.target.value)}>
      {LANGUAGES.map((item) => (
        <option key={item.code} value={item.code}>
          {item.native} · {item.name}
        </option>
      ))}
    </select>
  );
}
