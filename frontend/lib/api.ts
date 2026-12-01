const API = "";

function timeoutMs(path: string) {
  return path.startsWith("/api/chat") ? 120000 : 12000;
}

export class AuthError extends Error {
  constructor(message = "Please sign in.") {
    super(message);
    this.name = "AuthError";
  }
}

function errorMessage(body: any) {
  if (body?.error?.message) return body.error.message;
  if (typeof body?.detail === "string") return body.detail;
  if (Array.isArray(body?.detail) && body.detail[0]?.msg) return body.detail[0].msg;
  return "Request failed";
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs(path));
  let response: Response;
  try {
    response = await fetch(`${API}${path}`, {
      credentials: "include",
      headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
      ...init,
      signal: init?.signal || controller.signal,
    });
  } catch (err) {
    const aborted = err instanceof DOMException && err.name === "AbortError";
    throw new Error(
      aborted
        ? "That took too long. Make sure the backend is running: python -m backend.main"
        : "Cannot reach the backend. In the project folder run: python -m backend.main",
    );
  } finally {
    clearTimeout(timer);
  }
  if (response.status === 401) {
    const body = await response.json().catch(() => ({}));
    throw new AuthError(errorMessage(body));
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(errorMessage(body));
  }
  return response.json();
}

export type ChatSource = {
  title?: string;
  source?: string;
  url?: string;
};

export type ChatStreamHandlers = {
  onToken: (text: string) => void;
  onReplace?: (text: string) => void;
  onDone: (meta: {
    conversation_id: string;
    risk_level?: string;
    language?: string;
    sources?: ChatSource[];
    response?: string;
    timings?: Record<string, unknown>;
  }) => void;
};

async function chatStream(
  message: string,
  conversation_id: string | undefined,
  _language_override: string | undefined,
  handlers: ChatStreamHandlers,
) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs("/api/chat"));
  let response: Response;
  try {
    response = await fetch(`${API}/api/chat`, {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        Accept: "text/event-stream",
      },
      body: JSON.stringify({
        message,
        conversation_id,
        language: _language_override,
        language_override: _language_override,
      }),
      signal: controller.signal,
    });
  } catch (err) {
    const aborted = err instanceof DOMException && err.name === "AbortError";
    throw new Error(
      aborted
        ? "That took too long. Make sure the backend is running: python -m backend.main"
        : "Cannot reach the backend. In the project folder run: python -m backend.main",
    );
  } finally {
    clearTimeout(timer);
  }
  if (response.status === 401) {
    const body = await response.json().catch(() => ({}));
    throw new AuthError(errorMessage(body));
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(errorMessage(body));
  }
  const contentType = response.headers.get("content-type") || "";
  if (!contentType.includes("text/event-stream")) {
    const result: any = await response.json();
    const reply = String(result?.response || "");
    if (reply) handlers.onToken(reply);
    handlers.onDone(result);
    return result;
  }
  const reader = response.body?.getReader();
  if (!reader) throw new Error("Streaming is not available in this browser.");
  const decoder = new TextDecoder();
  let buffer = "";
  let doneMeta: any = null;
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split("\n\n");
    buffer = parts.pop() || "";
    for (const part of parts) {
      const line = part
        .split("\n")
        .filter((item) => item.startsWith("data:"))
        .map((item) => item.slice(5).trim())
        .join("");
      if (!line) continue;
      let event: any;
      try {
        event = JSON.parse(line);
      } catch {
        continue;
      }
      if (event.type === "token" && event.text) handlers.onToken(event.text);
      if (event.type === "replace" && event.text) handlers.onReplace?.(event.text);
      if (event.type === "done") doneMeta = event;
      if (event.type === "error") {
        throw new Error(event.text || "Sahaya could not finish that reply. Send it again.");
      }
    }
  }
  if (doneMeta) handlers.onDone(doneMeta);
  return doneMeta;
}

export const api = {
  signup: (email: string, password: string, language: string) =>
    request("/api/auth/signup", {
      method: "POST",
      body: JSON.stringify({ email: email.trim(), password, preferred_language: language }),
    }),
  login: (email: string, password: string) =>
    request("/api/auth/login", { method: "POST", body: JSON.stringify({ email: email.trim(), password }) }),
  logout: () => request("/api/auth/logout", { method: "POST" }),
  me: () => request("/api/auth/me"),
  chat: (message: string, conversation_id?: string, _language_override?: string) =>
    request("/api/chat", {
      method: "POST",
      body: JSON.stringify({
        message,
        conversation_id,
        language: _language_override,
        language_override: _language_override,
      }),
    }),
  chatStream,
  resources: () => request("/api/resources"),
  tools: () => request("/api/tools"),
  journalList: () => request("/api/journal"),
  journalCreate: (title: string, body: string, mood?: number) =>
    request("/api/journal", { method: "POST", body: JSON.stringify({ title, body, mood }) }),
  journalDelete: (id: string) => request(`/api/journal/${id}`, { method: "DELETE" }),
  conversations: () => request("/api/conversations"),
  conversation: (id: string) => request(`/api/conversations/${id}`),
  conversationDelete: (id: string) => request(`/api/conversations/${id}`, { method: "DELETE" }),
  moodList: () => request("/api/mood"),
  moodCreate: (payload: object) => request("/api/mood", { method: "POST", body: JSON.stringify(payload) }),
  speechStatus: () => request("/api/speech/status"),
  speechVoices: () => request("/api/speech/voices") as Promise<{ voices: { id: string; name: string; group?: string; language?: string | null }[] }>,
  transcribe: async (blob: Blob, language?: string) => {
    const body = new FormData();
    body.append("file", blob, "clip.webm");
    if (language) body.append("language", language);
    const query = language ? `?language=${encodeURIComponent(language)}` : "";
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 60000);
    const response = await fetch(`/api/speech/transcribe${query}`, {
      method: "POST",
      credentials: "include",
      body,
      signal: controller.signal,
    }).finally(() => clearTimeout(timer));
    if (response.status === 401) {
      const payload = await response.json().catch(() => ({}));
      throw new AuthError(errorMessage(payload));
    }
    if (!response.ok) {
      const payload = await response.json().catch(() => ({}));
      throw new Error(errorMessage(payload));
    }
    return response.json() as Promise<{ text: string; available: boolean; reason?: string | null }>;
  },
  speak: async (text: string, language?: string, risk?: string, signal?: AbortSignal, voice?: string) => {
    const response = await fetch("/api/speech/speak", {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, language, voice, risk_level: risk || "low" }),
      signal,
    });
    if (response.status === 401) {
      const payload = await response.json().catch(() => ({}));
      throw new AuthError(errorMessage(payload));
    }
    if (!response.ok) {
      const payload = await response.json().catch(() => ({}));
      throw new Error(errorMessage(payload));
    }
    const type = response.headers.get("content-type") || "";
    if (!type.includes("audio")) {
      const payload = await response.json().catch(() => ({}));
      throw new Error(payload.reason || "Speech playback is not installed.");
    }
    return response.blob();
  },
};
