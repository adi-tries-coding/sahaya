"use client";

export type StudioVoice = {
  id: string;
  name: string;
  group?: string;
  language?: string | null;
};

const GROUP_LABEL: Record<string, string> = {
  cloned: "Your voices",
  designed: "VoiceStudio voices",
};

export function VoiceSelect({
  value,
  voices,
  onChange,
  className = "mt-2 w-full bg-verandah p-2",
}: {
  value: string;
  voices: StudioVoice[];
  onChange: (id: string) => void;
  className?: string;
}) {
  const groups = ["cloned", "designed"];
  const leftover = voices.filter((voice) => !groups.includes(voice.group || ""));
  return (
    <select className={className} value={value} onChange={(event) => onChange(event.target.value)}>
      {groups.map((group) => {
        const items = voices.filter((voice) => (voice.group || "designed") === group);
        if (!items.length) return null;
        return (
          <optgroup key={group} label={GROUP_LABEL[group] || group}>
            {items.map((voice) => (
              <option key={voice.id} value={voice.id}>
                {voice.name}
              </option>
            ))}
          </optgroup>
        );
      })}
      {leftover.map((voice) => (
        <option key={voice.id} value={voice.id}>
          {voice.name}
        </option>
      ))}
    </select>
  );
}
