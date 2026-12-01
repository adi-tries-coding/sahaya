"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { useLocale } from "@/lib/useLocale";
import type { Copy } from "@/lib/i18n";

type Phase = { id: "in" | "hold" | "out" | "rest"; label: string; ms: number };

const SMALL = 0.7;
const LARGE = 1.55;

function patterns(t: Copy) {
  return {
    verandah: {
      name: t.breathVerandah,
      hint: t.breathVerandahHint,
      steps: [
        { id: "in" as const, label: t.breatheIn, ms: 4000 },
        { id: "hold" as const, label: t.hold, ms: 2000 },
        { id: "out" as const, label: t.breatheOut, ms: 6000 },
      ],
    },
    box: {
      name: t.breathBox,
      hint: t.breathBoxHint,
      steps: [
        { id: "in" as const, label: t.breatheIn, ms: 4000 },
        { id: "hold" as const, label: t.hold, ms: 4000 },
        { id: "out" as const, label: t.breatheOut, ms: 4000 },
        { id: "rest" as const, label: t.restEmpty, ms: 4000 },
      ],
    },
    four78: {
      name: t.breath478,
      hint: t.breath478Hint,
      steps: [
        { id: "in" as const, label: t.breatheIn, ms: 4000 },
        { id: "hold" as const, label: t.hold, ms: 7000 },
        { id: "out" as const, label: t.breatheOut, ms: 8000 },
      ],
    },
  };
}

function easeInOut(t: number) {
  return t < 0.5 ? 2 * t * t : 1 - (2 * (1 - t) * (1 - t)) / 1;
}

function rangeFor(id: Phase["id"]): [number, number] {
  if (id === "in") return [SMALL, LARGE];
  if (id === "out") return [LARGE, SMALL];
  if (id === "hold") return [LARGE, LARGE];
  return [SMALL, SMALL];
}

export default function ToolsPage() {
  const { t } = useLocale();
  const PATTERNS = patterns(t);
  const GROUNDING = [t.ground1, t.ground2, t.ground3, t.ground4, t.ground5];
  const UNCLENCH = [t.unclench1, t.unclench2, t.unclench3, t.unclench4, t.unclench5];
  const ORIENT = [t.orient1, t.orient2, t.orient3, t.orient4];
  const [pattern, setPattern] = useState<keyof ReturnType<typeof patterns>>("verandah");
  const [running, setRunning] = useState(false);
  const [stepIndex, setStepIndex] = useState(0);
  const [scale, setScale] = useState(SMALL);
  const [ground, setGround] = useState(0);
  const [unclench, setUnclench] = useState(0);
  const [orient, setOrient] = useState(0);
  const frame = useRef(0);

  const current = PATTERNS[pattern];
  const phase = current.steps[stepIndex] || current.steps[0];

  useEffect(() => {
    if (!running) {
      setScale(SMALL);
      setStepIndex(0);
      return;
    }

    const steps = PATTERNS[pattern].steps;
    let cancelled = false;
    let index = 0;
    setStepIndex(0);

    const play = (i: number) => {
      if (cancelled) return;
      const step = steps[i];
      setStepIndex(i);
      const [from, to] = rangeFor(step.id);
      const start = performance.now();

      const tick = (now: number) => {
        if (cancelled) return;
        const t = Math.min(1, (now - start) / step.ms);
        const mix = step.id === "hold" || step.id === "rest" ? 0 : easeInOut(t);
        setScale(from + (to - from) * mix);
        if (t < 1) {
          frame.current = requestAnimationFrame(tick);
        } else {
          play((i + 1) % steps.length);
        }
      };

      frame.current = requestAnimationFrame(tick);
    };

    play(index);
    return () => {
      cancelled = true;
      cancelAnimationFrame(frame.current);
    };
  }, [running, pattern]);

  return (
    <main className="mx-auto max-w-3xl p-8">
      <Link href="/courtyard" className="text-sm text-leaf/60">
        {t.backToChat}
      </Link>
      <h1 className="font-display mt-4 text-4xl">{t.practicesTitle}</h1>
      <p className="mt-2 text-leaf/70">{t.practicesHelp}</p>

      <section className="leaf-card mt-8 p-6">
        <h2 className="font-display text-2xl">{t.breathing}</h2>
        <label className="mt-3 block text-sm">
          {t.pattern}
          <select className="mt-1 w-full p-2" value={pattern} onChange={(e) => setPattern(e.target.value as keyof ReturnType<typeof patterns>)}>
            {Object.entries(PATTERNS).map(([id, item]) => (
              <option key={id} value={id}>
                {item.name}
              </option>
            ))}
          </select>
        </label>
        <p className="mt-2 text-sm text-leaf/65">{current.hint}</p>
        <div className="mt-6 flex h-64 flex-col items-center justify-center overflow-visible">
          <div
            className="breath-orb"
            style={{
              transform: `scale(${scale})`,
              boxShadow: `0 0 ${8 + scale * 22}px rgba(138, 106, 56, ${0.12 + (scale - SMALL) * 0.35})`,
            }}
          />
          <p className="font-display mt-8 text-2xl">{running ? phase.label : t.ready}</p>
        </div>
        <button className="mt-2 bg-grove px-4 py-2 text-leaf" onClick={() => setRunning((v) => !v)}>
          {running ? t.pause : t.begin}
        </button>
      </section>

      <section className="leaf-card mt-8 p-6">
        <h2 className="font-display text-2xl">{t.groundingTitle}</h2>
        <div className="mt-3 flex gap-1">
          {GROUNDING.map((_, i) => (
            <span key={i} className={`h-1 flex-1 ${i <= ground ? "bg-wick/70" : "bg-moss/40"}`} />
          ))}
        </div>
        <p className="mt-4 text-lg">{GROUNDING[ground]}</p>
        <button className="mt-4 bg-grove px-4 py-2 text-leaf" onClick={() => setGround((s) => (s + 1) % GROUNDING.length)}>
          {t.nextSense}
        </button>
      </section>

      <section className="leaf-card mt-8 p-6">
        <h2 className="font-display text-2xl">{t.unclenchTitle}</h2>
        <p className="mt-2 text-sm text-leaf/65">{t.unclenchHint}</p>
        <p className="mt-4 text-lg">{UNCLENCH[unclench]}</p>
        <button className="mt-4 bg-grove px-4 py-2 text-leaf" onClick={() => setUnclench((s) => (s + 1) % UNCLENCH.length)}>
          {t.next}
        </button>
      </section>

      <section className="leaf-card mt-8 p-6">
        <h2 className="font-display text-2xl">{t.orientTitle}</h2>
        <p className="mt-2 text-sm text-leaf/65">{t.orientHint}</p>
        <p className="mt-4 text-lg">{ORIENT[orient]}</p>
        <button className="mt-4 bg-grove px-4 py-2 text-leaf" onClick={() => setOrient((s) => (s + 1) % ORIENT.length)}>
          {t.next}
        </button>
      </section>

      <section className="leaf-card mt-8 p-6">
        <h2 className="font-display text-2xl">{t.nextStepTitle}</h2>
        <p className="mt-2 text-leaf/80">{t.nextStepBody}</p>
      </section>
    </main>
  );
}
