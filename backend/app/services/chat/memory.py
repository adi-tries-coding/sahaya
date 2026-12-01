"""Lightweight provenance for personal facts.

Chat does not retrieve journal entries. `journal` remains an empty source until
an explicit retrieval feature is added later.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

JOURNAL_CLAIMS = (
    "based on your past entries",
    "based on your journal",
    "your past entries",
    "you wrote in your journal",
    "you mentioned in your journal",
    "from your journal",
    "your journal says",
    "looking at your journal",
    "i read your journal",
    "i searched your journal",
    "in your journal yesterday",
    "what you wrote in your journal",
)

# Claims a prior episode outside this supplied history. Not a ban on "remember" / "you said".
OUTSIDE_SESSION = (
    re.compile(r"you told me last (week|night|month|time)\b", re.I),
    re.compile(r"\blast week you (told|said)\b", re.I),
    re.compile(r"\byesterday you (told|said|wrote)\b", re.I),
)

EARLIER_CLAIMS = (
    "you told me earlier",
    "as you told me earlier",
    "last time you said",
    "last time you told",
    "i remember you",
    "i remember that you",
    "you mentioned earlier that",
)

CONTENT_STOP = {
    "told",
    "week",
    "last",
    "that",
    "your",
    "were",
    "have",
    "from",
    "with",
    "about",
    "this",
    "they",
    "them",
    "said",
    "remember",
    "wrote",
    "journal",
    "yesterday",
    "earlier",
}

CLARIFY = "I don't have that saved from you. If it matters, you can tell me again."


@dataclass
class MemoryContext:
    """Internal sources for this turn. Not shown to the user as metadata."""

    user_facts: str = ""
    prior_user_facts: str = ""
    journal_requested: bool = False
    journal_records: list[dict] = field(default_factory=list)
    knowledge: str = ""
    knowledge_kind: str = "none"

    def system_note(self) -> str:
        journal = (
            "retrieved authorized records"
            if self.journal_records
            else "not retrieved — do not say a journal was read"
        )
        knowledge = "present" if self.knowledge.strip() else "none"
        return (
            "Provenance for this turn: conversation=user messages in the supplied history; "
            f"journal={journal}; knowledge_base={knowledge}; unknown=anything else. "
            "Assistant turns are unverified unless they restated a user fact."
        )

    def context_block(self) -> str:
        if not self.knowledge.strip():
            return ""
        return "Reference material (not the user's life):\n" + self.knowledge.strip()


def journal_requested(text: str) -> bool:
    low = (text or "").lower()
    return "journal" in low or "diary" in low or "what i wrote" in low or "what did i write" in low


def user_fact_blob(history: list[dict], current: str = "") -> str:
    parts = [current or ""]
    for turn in history or []:
        if turn.get("role") == "user":
            parts.append(str(turn.get("text") or ""))
    return "\n".join(parts)


def strip_unverified_assistant_claims(history: list[dict]) -> list[dict]:
    """Assistant guesses must not re-enter the prompt as user facts."""
    kept: list[dict] = []
    empty = MemoryContext()
    for turn in history or []:
        if turn.get("role") != "assistant":
            kept.append(turn)
            continue
        text = str(turn.get("text") or "")
        if looks_like_fabricated_memory(text, empty):
            continue
        kept.append(turn)
    return kept


def build_memory_context(
    history: list[dict],
    current_user_text: str,
    journal_rows: list[dict] | None,
    knowledge: str,
    requested: bool,
) -> MemoryContext:
    return MemoryContext(
        user_facts=user_fact_blob(history, current_user_text),
        prior_user_facts=user_fact_blob(history, ""),
        journal_requested=requested,
        journal_records=list(journal_rows or []),
        knowledge=knowledge or "",
        knowledge_kind="knowledge_base" if (knowledge or "").strip() else "none",
    )


def _content_tokens(text: str) -> set[str]:
    return {tok for tok in re.findall(r"[a-z]{4,}", (text or "").lower()) if tok not in CONTENT_STOP}


def looks_like_fabricated_memory(reply: str, memory: MemoryContext) -> bool:
    low = (reply or "").lower()
    facts = (memory.user_facts or "").lower()
    if any(claim in low for claim in JOURNAL_CLAIMS) and not memory.journal_records:
        return True
    if any(claim in low for claim in EARLIER_CLAIMS) and not (memory.prior_user_facts or "").strip():
        return True
    for pattern in OUTSIDE_SESSION:
        if pattern.search(low):
            extras = _content_tokens(pattern.sub(" ", low))
            if extras and not (extras & _content_tokens(facts)):
                return True
    return False


def revise_if_fabricated(reply: str, memory: MemoryContext) -> str:
    if looks_like_fabricated_memory(reply, memory):
        return CLARIFY
    return reply


_PHONE = re.compile(r"(?:\+91[-\s]?)?(?:1800[-\s]?\d{3}[-\s]?\d{4}|[6-9]\d{9}|14416|112)")


def _yaml_phone_digits() -> set[str]:
    from pathlib import Path

    import yaml

    from app.core.config import get_settings

    allowed = {"14416", "112"}
    try:
        path = Path(get_settings().crisis_resources_path)
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        for item in data.get("resources") or []:
            for phone in item.get("phones") or []:
                allowed.add(re.sub(r"\D", "", str(phone)))
    except Exception:
        pass
    return allowed


def invented_helpline(text: str) -> bool:
    allowed = _yaml_phone_digits()
    for match in _PHONE.findall(text or ""):
        digits = re.sub(r"\D", "", match)
        if digits.startswith("91") and len(digits) >= 12:
            digits = digits[2:]
        if digits and digits not in allowed:
            return True
    return False
