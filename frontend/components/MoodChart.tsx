"use client";

type Mood = { mood: number; stress: number; energy: number };

const W = 320;
const H = 150;
const L = 28;
const R = 12;
const T = 14;
const B = 28;

function yFor(value: number) {
  const clamped = Math.min(10, Math.max(1, value));
  return T + ((10 - clamped) / 9) * (H - T - B);
}

function linePath(values: number[]) {
  if (!values.length) return "";
  const inner = W - L - R;
  return values
    .map((value, i) => {
      const x = L + (values.length === 1 ? inner / 2 : (i / (values.length - 1)) * inner);
      const y = yFor(value);
      return `${i === 0 ? "M" : "L"} ${x.toFixed(1)} ${y.toFixed(1)}`;
    })
    .join(" ");
}

function areaPath(values: number[]) {
  const line = linePath(values);
  if (!line) return "";
  const inner = W - L - R;
  const lastX = L + (values.length === 1 ? inner / 2 : inner);
  return `${line} L ${lastX.toFixed(1)} ${H - B} L ${L} ${H - B} Z`;
}

export function MoodChart({
  rows,
  title,
  empty,
  caption,
  moodLegend,
  stressLegend,
}: {
  rows: Mood[];
  title: string;
  empty: string;
  caption: string;
  moodLegend: string;
  stressLegend: string;
}) {
  const data = rows.slice(-14);
  const moods = data.map((row) => row.mood);
  const stresses = data.map((row) => row.stress);

  if (!data.length) {
    return (
      <div className="leaf-card mt-8 p-6">
        <p className="font-display text-xl">{title}</p>
        <p className="mt-2 text-sm text-leaf/60">{empty}</p>
        <svg viewBox={`0 0 ${W} ${H}`} className="mt-4 w-full" aria-hidden>
          {[1, 4, 7, 10].map((tick) => (
            <g key={tick}>
              <line x1={L} x2={W - R} y1={yFor(tick)} y2={yFor(tick)} stroke="#2d4a41" strokeWidth="1" />
              <text x={4} y={yFor(tick) + 3} fill="#6f8578" fontSize="8">
                {tick}
              </text>
            </g>
          ))}
        </svg>
      </div>
    );
  }

  const moodLine = linePath(moods);
  const stressLine = linePath(stresses);

  return (
    <div className="leaf-card mt-8 p-6">
      <p className="font-display text-xl">{title}</p>
      <p className="mt-1 text-xs uppercase tracking-widest text-leaf/45">{caption}</p>
      <svg viewBox={`0 0 ${W} ${H}`} className="mt-4 w-full" role="img" aria-label="Mood and stress over recent check-ins">
        {[1, 4, 7, 10].map((tick) => (
          <g key={tick}>
            <line x1={L} x2={W - R} y1={yFor(tick)} y2={yFor(tick)} stroke="#2d4a41" strokeWidth="1" />
            <text x={4} y={yFor(tick) + 3} fill="#6f8578" fontSize="8">
              {tick}
            </text>
          </g>
        ))}
        <path d={areaPath(moods)} fill="#35584a55" />
        <path d={moodLine} fill="none" stroke="#8aa090" strokeWidth="2" strokeLinejoin="round" className="chart-draw" />
        <path d={stressLine} fill="none" stroke="#7a3a42" strokeWidth="1.5" strokeDasharray="4 3" strokeLinejoin="round" className="chart-draw" />
        {moods.map((value, i) => {
          const inner = W - L - R;
          const x = L + (moods.length === 1 ? inner / 2 : (i / (moods.length - 1)) * inner);
          return <circle key={i} cx={x} cy={yFor(value)} r="2.4" fill="#c2ceba" />;
        })}
      </svg>
      <div className="mt-3 flex gap-6 text-xs text-leaf/60">
        <span>{moodLegend}</span>
        <span>{stressLegend}</span>
      </div>
    </div>
  );
}
