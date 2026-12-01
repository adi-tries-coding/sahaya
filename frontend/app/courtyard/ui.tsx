"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { AuthError, api } from "@/lib/api";
import { ScriptRiver } from "@/components/ScriptRiver";
import { LanguageSelect } from "@/components/LanguageSelect";
import { VoiceSelect, type StudioVoice } from "@/components/VoiceSelect";
import { useLocale } from "@/lib/useLocale";
import { isLocale } from "@/lib/languages";

type ChatTurn = {
  role: "user" | "assistant";
  text: string;
  language?: string;
  risk?: string;
  sources?: { title?: string; source?: string; url?: string }[];
  timings?: Record<string, unknown>;
};

type ChatSummary = {
  id: string;
  title: string;
};

function TypingDots() {
  return (
    <p className="chat-ellipsis" aria-label="Sahaya is writing">
      <span>.</span>
      <span>.</span>
      <span>.</span>
    </p>
  );
}

export default function CourtyardPage() {
  const router = useRouter();
  const [preferred, setPreferred] = useState<string>();
  const { locale, setLocale, t } = useLocale(preferred);
  const [text, setText] = useState("");
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [conversationId, setConversationId] = useState<string>();
  const [chats, setChats] = useState<ChatSummary[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const scrollerRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const stickToBottom = useRef(true);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);
  const [recording, setRecording] = useState(false);
  const [voiceReady, setVoiceReady] = useState(false);
  const [ttsReady, setTtsReady] = useState(false);
  const [studioVoices, setStudioVoices] = useState<StudioVoice[]>([]);
  const [studioVoice, setStudioVoice] = useState("");
  const [speakingIndex, setSpeakingIndex] = useState<number | null>(null);
  const playerRef = useRef<HTMLAudioElement | null>(null);
  const speakAbortRef = useRef<AbortController | null>(null);
  const interruptRef = useRef(false);
  const conversationRef = useRef<string | undefined>(undefined);

  useEffect(() => {
    conversationRef.current = conversationId;
  }, [conversationId]);

  const refreshChats = useCallback(async () => {
    try {
      const rows: any = await api.conversations();
      const list = Array.isArray(rows) ? rows : [];
      setChats(
        list.map((row: any) => ({
          id: String(row.id),
          title: String(row.title || "New chat").trim() || "New chat",
        })),
      );
    } catch (err) {
      if (err instanceof AuthError) {
        router.replace("/login");
      }
    }
  }, [router]);

  useEffect(() => {
    api
      .me()
      .then((user: any) => {
        if (typeof user?.preferred_language === "string" && isLocale(user.preferred_language)) {
          setPreferred(user.preferred_language);
        }
        return refreshChats();
      })
      .catch(() => router.replace("/login"));
  }, [router, refreshChats]);

  function scrollToBottom() {
    const el = scrollerRef.current;
    if (!el || !stickToBottom.current) return;
    el.scrollTop = el.scrollHeight;
  }

  useEffect(() => {
    scrollToBottom();
  }, [turns, busy]);

  useEffect(() => {
    const stored = window.localStorage.getItem("sahaya_tts_voice") || "";
    const cachedVoices = window.sessionStorage.getItem("sahaya_tts_voices");
    if (cachedVoices) {
      try {
        const rows = JSON.parse(cachedVoices) as StudioVoice[];
        if (Array.isArray(rows) && rows.length) {
          setStudioVoices(rows);
          const ids = new Set(rows.map((item) => item.id));
          setStudioVoice(stored && ids.has(stored) ? stored : rows[0].id);
        }
      } catch {
        window.sessionStorage.removeItem("sahaya_tts_voices");
      }
    }
    api
      .speechStatus()
      .then((info: { stt?: boolean; tts?: boolean }) => {
        setVoiceReady(Boolean(info?.stt));
        setTtsReady(Boolean(info?.tts));
      })
      .catch(() => {
        setVoiceReady(false);
        setTtsReady(false);
      });
    api
      .speechVoices()
      .then((payload) => {
        const rows = Array.isArray(payload?.voices) ? payload.voices : [];
        setStudioVoices(rows);
        if (rows.length) window.sessionStorage.setItem("sahaya_tts_voices", JSON.stringify(rows));
        const ids = new Set(rows.map((item) => item.id));
        const next = stored && ids.has(stored) ? stored : rows[0]?.id || "";
        setStudioVoice(next);
      })
      .catch(() => setStudioVoices([]));
    return () => {
      recorderRef.current?.stop();
      playerRef.current?.pause();
    };
  }, []);

  function onThreadScroll() {
    const el = scrollerRef.current;
    if (!el) return;
    const distance = el.scrollHeight - el.scrollTop - el.clientHeight;
    stickToBottom.current = distance < 96;
  }

  function startNewChat() {
    if (busy) return;
    setConversationId(undefined);
    setTurns([]);
    setError("");
    requestAnimationFrame(() => inputRef.current?.focus());
  }

  async function openChat(id: string) {
    if (busy || id === conversationId) return;
    setError("");
    try {
      const data: any = await api.conversation(id);
      const loaded: ChatTurn[] = Array.isArray(data?.messages)
        ? data.messages
            .filter((item: any) => item?.role === "user" || item?.role === "assistant")
            .map((item: any) => ({
              role: item.role,
              text: String(item.text || ""),
              risk: item.risk,
            }))
        : [];
      setConversationId(id);
      setTurns(loaded);
      stickToBottom.current = true;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not open chat");
    }
  }

  async function removeChat(id: string) {
    if (busy) return;
    try {
      await api.conversationDelete(id);
      if (conversationId === id) {
        setConversationId(undefined);
        setTurns([]);
      }
      await refreshChats();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete chat");
    }
  }

  function stopPlayback() {
    interruptRef.current = true;
    speakAbortRef.current?.abort();
    speakAbortRef.current = null;
    playerRef.current?.pause();
    playerRef.current = null;
    setSpeakingIndex(null);
  }

  async function playReply(reply: string, risk: string | undefined, index: number, language?: string) {
    if (!ttsReady || !reply.trim() || risk === "crisis" || interruptRef.current) return;
    speakAbortRef.current?.abort();
    const controller = new AbortController();
    speakAbortRef.current = controller;
    playerRef.current?.pause();
    setSpeakingIndex(index);
    try {
      const blob = await api.speak(reply, language || locale, risk, controller.signal, studioVoice || undefined);
      if (interruptRef.current) return;
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      playerRef.current = audio;
      audio.onended = () => {
        setSpeakingIndex(null);
        URL.revokeObjectURL(url);
      };
      await audio.play();
    } catch (err) {
      setSpeakingIndex(null);
      if (controller.signal.aborted) return;
      setError(err instanceof Error ? err.message : t.voiceUnavailable);
    }
  }

  async function listen(turn: ChatTurn, index: number) {
    if (speakingIndex === index) {
      stopPlayback();
      return;
    }
    interruptRef.current = false;
    await playReply(turn.text, turn.risk, index, turn.language || locale);
  }

  async function toggleVoice() {
    if (speakingIndex !== null || playerRef.current) {
      stopPlayback();
      return;
    }
    if (busy) {
      interruptRef.current = true;
      return;
    }
    if (recording) {
      recorderRef.current?.stop();
      return;
    }
    if (!voiceReady || !navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      setError(t.voiceUnavailable);
      return;
    }
    interruptRef.current = false;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      chunksRef.current = [];
      recorder.ondataavailable = (event) => {
        if (event.data.size) chunksRef.current.push(event.data);
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach((track) => track.stop());
        setRecording(false);
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || "audio/webm" });
        if (!blob.size) return;
        setBusy(true);
        setError("");
        try {
          const result = await api.transcribe(blob, locale);
          if (!result.available) {
            setError(result.reason || t.voiceUnavailable);
            return;
          }
          const spoken = (result.text || "").trim();
          if (!spoken) {
            setError(t.voiceMissed);
            return;
          }
          await sendMessage(spoken, true);
        } catch (err) {
          setError(err instanceof Error ? err.message : t.voiceUnavailable);
        } finally {
          setBusy(false);
        }
      };
      recorderRef.current = recorder;
      recorder.start();
      setRecording(true);
      setError("");
    } catch {
      setError(t.voiceDenied);
    }
  }

  async function sendMessage(message: string, fromVoice: boolean) {
    stickToBottom.current = true;
    setTurns((current) => [
      ...current,
      { role: "user", text: message },
      { role: "assistant", text: "" },
    ]);
    setBusy(true);
    setError("");
    requestAnimationFrame(() => {
      scrollToBottom();
      if (!fromVoice) inputRef.current?.focus();
    });
    let assembled = "";
    let risk: string | undefined;
    let replyLanguage = locale;
    let replyIndex = 1;
    try {
      await api.chatStream(message, conversationRef.current, locale, {
        onToken: (chunk) => {
          assembled += chunk;
          setTurns((current) => {
            const next = [...current];
            const last = next[next.length - 1];
            if (last?.role === "assistant") {
              next[next.length - 1] = { ...last, text: last.text + chunk };
            }
            return next;
          });
        },
        onReplace: (nextText) => {
          assembled = nextText;
          setTurns((current) => {
            const next = [...current];
            const last = next[next.length - 1];
            if (last?.role === "assistant") {
              next[next.length - 1] = { ...last, text: nextText };
            }
            return next;
          });
        },
        onDone: (meta) => {
          assembled = String(meta.response || assembled || "").trim();
          risk = meta.risk_level;
          if (meta.language) replyLanguage = meta.language;
          if (meta.conversation_id) setConversationId(meta.conversation_id);
          setTurns((current) => {
            const next = [...current];
            const last = next[next.length - 1];
            if (last?.role === "assistant") {
              next[next.length - 1] = {
                ...last,
                text: assembled,
                language: meta.language || locale,
                risk: meta.risk_level,
                sources: Array.isArray(meta.sources) ? meta.sources : [],
                timings: meta.timings && typeof meta.timings === "object" ? meta.timings : undefined,
              };
              replyIndex = next.length - 1;
            }
            return next;
          });
        },
      });
      if (!assembled.trim()) {
        throw new Error("Sahaya sent an empty reply. Send the message again.");
      }
      await refreshChats();
      if (fromVoice) await playReply(assembled, risk, replyIndex, replyLanguage);
    } catch (err) {
      if (err instanceof AuthError || (err instanceof Error && /sign in/i.test(err.message))) {
        router.replace("/login");
        return;
      }
      setTurns((current) => {
        const next = [...current];
        const last = next[next.length - 1];
        if (last?.role === "assistant" && !String(last.text || "").trim()) {
          next.pop();
        }
        return next;
      });
      setError(err instanceof Error ? err.message : "Could not send");
    } finally {
      setBusy(false);
      requestAnimationFrame(() => inputRef.current?.focus());
    }
  }

  async function send(event: FormEvent) {
    event.preventDefault();
    if (!text.trim() || busy || recording) return;
    const message = text.trim();
    setText("");
    await sendMessage(message, false);
  }

  const waiting = busy && !turns[turns.length - 1]?.text;

  return (
    <div className="relative h-dvh overflow-hidden">
      <div className="pointer-events-none absolute inset-x-0 top-4 overflow-hidden px-6 md:px-10">
        <ScriptRiver direction="horizontal" />
      </div>
      <div className="grid h-full pt-12 md:grid-cols-[240px_1fr]">
      <aside className="flex min-h-0 flex-col overflow-hidden border-r border-leaf/10 p-6">
        <p className="shrink-0 font-display text-3xl">{t.product}</p>
        <button
          className="leaf-card focus-ring mt-6 w-full px-4 py-3 text-left text-sm"
          type="button"
          onClick={startNewChat}
        >
          {t.newChat}
        </button>
        <p className="mt-6 shrink-0 text-xs uppercase tracking-widest text-leaf/50">{t.chats}</p>
        <div className="mt-3 min-h-0 flex-1 space-y-1 overflow-y-auto">
          {chats.map((chat) => (
            <div
              key={chat.id}
              className={`group flex items-center gap-1 rounded-sm ${
                chat.id === conversationId ? "bg-moss/25" : "hover:bg-moss/10"
              }`}
            >
              <button
                className="focus-ring min-w-0 flex-1 truncate px-3 py-2 text-left text-sm"
                type="button"
                onClick={() => openChat(chat.id)}
              >
                {chat.title}
              </button>
              <button
                className="focus-ring mr-1 px-2 py-1 text-sm text-leaf/40 hover:text-madder"
                type="button"
                aria-label={t.deleteChat}
                title={t.deleteChat}
                onClick={() => removeChat(chat.id)}
              >
                ×
              </button>
            </div>
          ))}
        </div>
        <nav className="mt-6 flex shrink-0 flex-col gap-3 text-sm">
          <Link href="/courtyard">{t.chat}</Link>
          <Link href="/courtyard/tools">{t.tools}</Link>
          <Link href="/courtyard/journal">{t.journal}</Link>
          <Link href="/courtyard/mood">{t.mood}</Link>
          <Link href="/courtyard/resources">{t.resources}</Link>
        </nav>
        <label className="mt-6 block shrink-0 text-xs uppercase tracking-widest text-leaf/50">
          {t.language}
          <LanguageSelect value={locale} onChange={setLocale} />
        </label>
        {ttsReady && studioVoices.length ? (
          <label className="mt-4 block shrink-0 text-xs uppercase tracking-widest text-leaf/50">
            {t.speakingVoice}
            <VoiceSelect
              value={studioVoice || studioVoices[0].id}
              voices={studioVoices}
              onChange={(id) => {
                setStudioVoice(id);
                window.localStorage.setItem("sahaya_tts_voice", id);
              }}
            />
          </label>
        ) : null}
      </aside>
      <section className="flex min-h-0 flex-col p-6 md:p-10">
        <p className="shrink-0 text-sm text-leaf/60">{t.disclaimer}</p>
        <div
          ref={scrollerRef}
          onScroll={onThreadScroll}
          className="mt-6 min-h-0 flex-1 space-y-4 overflow-y-auto"
        >
          {turns.length === 0 ? (
            <div className="leaf-card max-w-xl p-6">
              <p className="font-display text-2xl">{t.tagline}</p>
              <p className="mt-2 text-sm">{t.invite}</p>
            </div>
          ) : null}
          {turns.map((turn, index) => (
            turn.role === "assistant" && !turn.text ? null : (
            <article
              key={index}
              className={turn.role === "user" ? "ml-auto max-w-xl border border-moss/50 bg-verandah p-4" : "leaf-card max-w-2xl p-5"}
            >
              <p className="whitespace-pre-wrap">{turn.text}</p>
              {turn.role === "assistant" && ttsReady ? (
                <button
                  className="mt-3 text-sm text-leaf/70 underline"
                  type="button"
                  onClick={() => listen(turn, index)}
                >
                  {speakingIndex === index ? t.stop : t.speak}
                </button>
              ) : null}
              {turn.risk === "crisis" ? <p className="mt-3 text-sm text-madder">{t.crisisBanner}</p> : null}
              {turn.role === "assistant" && turn.sources && turn.sources.length > 0 ? (
                <div className="mt-4 border-t border-leaf/10 pt-3 text-xs text-leaf/60">
                  <p className="uppercase tracking-widest">{t.sources}</p>
                  <ul className="mt-2 space-y-1">
                    {turn.sources.map((source, sourceIndex) => (
                      <li key={`${source.title || "src"}-${sourceIndex}`}>
                        {source.url ? (
                          <a href={source.url} className="underline" target="_blank" rel="noreferrer">
                            {source.title || source.source}
                          </a>
                        ) : (
                          <span>{source.title || source.source}</span>
                        )}
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}
              {turn.role === "assistant" && turn.timings ? (
                <p className="mt-2 font-mono text-[10px] text-leaf/40">
                  {String(turn.timings.ttft_ms ?? "–")}ms ttft · {String(turn.timings.total_ms ?? "–")}ms · {String(turn.timings.intent || "")} · {String(turn.timings.risk || turn.risk || "")}
                  {turn.timings.rag_used ? ` · rag ${String(turn.timings.rag_hits)}` : ""}
                </p>
              ) : null}
            </article>
            )
          ))}
          {waiting ? (
            <article className="leaf-card max-w-2xl p-5" aria-live="polite">
              <TypingDots />
            </article>
          ) : null}
        </div>
        <form onSubmit={send} className="mt-4 flex shrink-0 gap-3">
          <input
            ref={inputRef}
            className="focus-ring flex-1 bg-verandah p-4"
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="type here"
            disabled={recording}
          />
          <button
            className="leaf-card focus-ring px-4"
            type="button"
            aria-pressed={recording || speakingIndex !== null}
            aria-label={recording ? t.listening : speakingIndex !== null ? t.stop : t.voice}
            title={voiceReady ? t.voice : t.voiceUnavailable}
            onClick={toggleVoice}
          >
            {recording ? t.listening : speakingIndex !== null ? t.stop : busy ? t.voiceWorking : t.voice}
          </button>
          <button className="leaf-card focus-ring px-5" disabled={busy || recording} type="submit">
            {busy ? t.sending : t.send}
          </button>
        </form>
        {error ? <p className="mt-2 shrink-0 text-madder">{error}</p> : null}
      </section>
      </div>
    </div>
  );
}
