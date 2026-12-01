from __future__ import annotations

from backend.services.llm.base import LLMRequest


class TemplateLLMProvider:
    """Used when Ollama is not running. Still grounded in retrieved RAG text."""

    name = "template"

    def generate(self, request: LLMRequest) -> str:
        sources_note = ""
        if request.retrieved:
            sources_note = (
                "Here is educational information from our knowledge sources:\n"
                f"{request.retrieved[:1200]}\n\n"
            )
        return (
            "Thank you for telling me this. I am Sahaya, a support and information "
            "assistant — not a doctor or therapist, and I cannot diagnose you. "
            f"{sources_note}"
            "Some people find it helpful to slow their breathing, write a short journal "
            "note, or talk with a trusted person. If this is getting too heavy, "
            "Tele-MANAS (14416 / 1800-891-4416) is a 24x7 government helpline in India. "
            "Would you like a breathing exercise, a grounding practice, or help finding professional support?"
        )
