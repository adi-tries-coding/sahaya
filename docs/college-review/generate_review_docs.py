"""Generate B.Tech Mini Project Review-1 documents for Sahaya."""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

OUT_DIR = Path(__file__).resolve().parent
PROJECT = "Sahaya"
SUBTITLE = "Multilingual Mental Health Support Chatbot"
REVIEW = "B.Tech, Mini Project — Review-1"


def _set_default_font(doc: Document, name: str = "Calibri", size: int = 11) -> None:
    style = doc.styles["Normal"]
    style.font.name = name
    style.font.size = Pt(size)
    style._element.rPr.rFonts.set(qn("w:eastAsia"), name)


def _title_block(doc: Document, main: str, sub: str, footer: str) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(main)
    run.bold = True
    run.font.size = Pt(22)
    run.font.color.rgb = RGBColor(0x1A, 0x5C, 0x4A)

    p2 = doc.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r2 = p2.add_run(sub)
    r2.font.size = Pt(14)

    p3 = doc.add_paragraph()
    p3.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r3 = p3.add_run(footer)
    r3.font.size = Pt(12)
    r3.italic = True

    doc.add_paragraph()


def _heading(doc: Document, text: str, level: int = 1) -> None:
    doc.add_heading(text, level=level)


def _bullets(doc: Document, items: list[str]) -> None:
    for item in items:
        doc.add_paragraph(item, style="List Bullet")


def _add_table(doc: Document, headers: list[str], rows: list[list[str]]) -> None:
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Table Grid"
    hdr = table.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].text = h
        for p in hdr[i].paragraphs:
            for r in p.runs:
                r.bold = True
    for ri, row in enumerate(rows):
        cells = table.rows[ri + 1].cells
        for ci, val in enumerate(row):
            cells[ci].text = val
    doc.add_paragraph()


def build_architecture_doc() -> Path:
    doc = Document()
    _set_default_font(doc)

    _title_block(
        doc,
        PROJECT,
        "System Architecture, Expected Application Output & Gantt chart",
        f"{PROJECT} · {REVIEW}",
    )

    _heading(doc, "System Architecture")
    doc.add_paragraph(
        f"{PROJECT} is organized into four layers — Presentation, Business Logic, "
        "Data/Service, and Device/Network. Four special features — Multilingual Indian NLP, "
        "Conditional RAG, Crisis Safety Bypass, and Local Open-Source LLM — are highlighted "
        "in the architecture description below."
    )

    _add_table(
        doc,
        ["Layer", "Components", "Role"],
        [
            [
                "Presentation",
                "Next.js 15 web app (Courtyard UI), login/signup, chat, journal, mood, tools, resources",
                "User-facing interface with streaming chat, language picker, and crisis banner",
            ],
            [
                "Business Logic",
                "FastAPI orchestrator, intent router, safety classifier, language pipeline, RAG retriever, LLM provider",
                "Routes messages, detects crisis, retrieves knowledge only when needed, generates replies",
            ],
            [
                "Data / Service",
                "SQLite (users, chats, journal, mood), FAISS vector store, YAML crisis resources, curated knowledge base",
                "Persistent storage and verified helpline data; no cloud dependency for core chat",
            ],
            [
                "Device / Network",
                "Ollama (local LLM); hash embeddings (not BGE-M3); IndicTrans2 optional; IndicXlit / IndicLID not installed",
                "Zero-cost inference on developer hardware; works offline after model download",
            ],
        ],
    )

    doc.add_paragraph(
        "Figure 1 (text diagram, no stock photos): "
        "Presentation (Next.js) → FastAPI → LID + Safety + Router → "
        "(optional RAG) → Ollama LLM → Parser → UI."
    )

    doc.add_page_break()
    _heading(doc, "Key Workflows")

    workflows = [
        (
            "Multilingual pipeline",
            "User message → script detection → IndicLID → transliteration (if romanized) → "
            "English hub → safety + routing → reply in user's language",
        ),
        (
            "Crisis safety bypass",
            "Inbound text → lexicon + classifier → if crisis: skip LLM → Tele-MANAS 14416 template from YAML",
        ),
        (
            "Conditional RAG",
            "Intent router (no LLM) → RAG only for knowledge/coping/resource queries above score threshold → "
            "FAISS top-k → labelled context → single LLM call",
        ),
        (
            "Natural conversation routing",
            "Greetings/thanks/bye → quick reply (no LLM); emotional share → LLM without RAG; "
            "resource query → YAML helplines, not vector search",
        ),
    ]
    for title, body in workflows:
        p = doc.add_paragraph()
        r = p.add_run(f"{title}: ")
        r.bold = True
        p.add_run(body)

    doc.add_page_break()
    _heading(doc, "Expected Application Output")
    doc.add_paragraph(
        "The screens below describe the expected look of the Sahaya web application across its "
        "core modules, in a calm green healthcare-support UI with rounded cards, readable typography, "
        "and accessible crisis information."
    )

    screens = [
        ("Landing / Home", "Introduction to Sahaya, sign-in and create-account entry points"),
        ("Login", "Email + password authentication with error feedback"),
        ("Sign up", "Account creation with password validation"),
        ("Courtyard (Chat)", "Main chat interface with streaming replies, sources panel, conversation sidebar"),
        ("Conversations list", "Past chats with titles; new chat and resume"),
        ("Resources", "Verified Indian helplines (Tele-MANAS 14416, KIRAN, etc.) from crisis_resources.yaml"),
        ("Tools — Breathing", "Guided breathing timer for grounding"),
        ("Tools — Grounding", "5-4-3-2-1 sensory grounding exercise"),
        ("Journal", "Private reflective journal entries tied to user account"),
        ("Mood check-in", "Simple mood logging for self-reflection"),
        ("Crisis banner", "Persistent helpline reminder; escalated template on high-risk messages"),
        ("Language selector", "23-language UI catalog; reply language follows detected message language"),
    ]

    _add_table(doc, ["Screen", "Description"], [[a, b] for a, b in screens])
    doc.add_paragraph(
        "No stock images. If a screenshot is added later, use only a capture of this project’s own UI."
    )

    doc.add_page_break()
    _heading(doc, "Gantt chart")
    _add_table(
        doc,
        ["Phase", "Activities", "Duration", "Status (Review-1)"],
        [
            ["Phase 1", "Literature review, problem definition, SDG alignment", "Weeks 1–2", "Completed"],
            ["Phase 2", "System architecture, tech stack selection, safety design", "Weeks 3–4", "Completed"],
            ["Phase 3", "Backend: FastAPI, SQLite, safety classifier, crisis YAML", "Weeks 5–7", "In progress"],
            ["Phase 4", "Multilingual pipeline (IndicLID, IndicTrans2, IndicXlit)", "Weeks 8–9", "Planned"],
            ["Phase 5", "RAG ingestion, FAISS index, conditional retrieval", "Weeks 10–11", "Planned"],
            ["Phase 6", "Frontend: Next.js courtyard, journal, mood, tools", "Weeks 12–14", "In progress"],
            ["Phase 7", "Ollama integration, streaming SSE, output parser", "Weeks 15–16", "In progress"],
            ["Phase 8", "Evaluation (safety + RAG), documentation, Review-2", "Weeks 17–20", "Planned"],
        ],
    )

    _heading(doc, "Summary")
    _bullets(
        doc,
        [
            "Support-first design — Sahaya listens and informs; it does not diagnose or replace clinicians.",
            "Safety-driven pipeline — crisis messages bypass free-form LLM and show verified Tele-MANAS helplines.",
            "Multilingual India-ready — English, Hindi, Kannada, and romanized Indic input with English-hub processing.",
            "Conditional RAG — knowledge retrieval runs only when intent and score warrant it, reducing latency and leakage.",
            "Open-source and zero-cost — Ollama, SQLite, FAISS, and Apache/MIT models; no paid API required for MVP.",
        ],
    )

    path = OUT_DIR / "Sahaya_AD_and_GC_Review1.docx"
    doc.save(path)
    return path


def build_literature_review_doc() -> Path:
    doc = Document()
    _set_default_font(doc)

    _title_block(
        doc,
        "Literature Review",
        f"PRJ : {PROJECT} — {SUBTITLE}",
        f"Mini Project — Review 1",
    )

    sections = [
        (
            "1. Abd-Alrazaq et al. (2020) — chatbot safety",
            (
                "Survey of mental-health chatbot apps: they can widen access, but they are not "
                "clinicians. Sahaya keeps that limit — support and information only, no diagnosis."
            ),
        ),
        (
            "2. Fitzpatrick et al. (2017) — Woebot",
            (
                "A short automated agent helped young adults talk about low mood. Sahaya uses the "
                "same idea of brief, conversational turns rather than long therapy essays."
            ),
        ),
        (
            "3. Goyal et al. (2023) — IndicTrans2",
            (
                "Open translation for Indian languages. Sahaya restores English model drafts into "
                "the user's language (Hindi and others) with this family of models, locally."
            ),
        ),
        (
            "4. Kumar et al. (2022) — IndicLID",
            (
                "Language identification for romanized Indic text. Needed so Hinglish and similar "
                "input is not treated as English-only chat."
            ),
        ),
        (
            "5. Lewis et al. (2020) — RAG",
            (
                "Retrieve curated documents instead of inventing facts. Sahaya uses conditional RAG "
                "for coping/education content and YAML helplines for crisis, not model-made numbers."
            ),
        ),
    ]

    for title, body in sections:
        _heading(doc, title, level=2)
        doc.add_paragraph(body)

    doc.add_page_break()
    _heading(doc, "References")
    refs = [
        "[1] Abd-Alrazaq, A., Alajlani, M., Alhuwail, D., et al. (2020). An overview of chatbot-based mobile mental health apps. JMIR mHealth and uHealth, 8(7), e16737.",
        "[2] Fitzpatrick, K. K., Darcy, A., & Vierhile, M. (2017). Delivering CBT to young adults with symptoms of depression using a fully automated conversational agent (Woebot). JMIR Mental Health, 4(2), e7785.",
        "[3] Goyal, N., Gao, J., Chaudhary, A., et al. (2023). The IndicTrans2 translation framework. Proceedings of ACL 2023.",
        "[4] Kumar, A., Prabhu, A., Joshi, A., et al. (2022). IndicLID: A corpus and model for language identification of romanized Indic text. LREC 2022.",
        "[5] Lewis, P., Perez, E., Piktus, A., et al. (2020). Retrieval-augmented generation for knowledge-intensive NLP tasks. Advances in Neural Information Processing Systems, 33.",
    ]
    for ref in refs:
        doc.add_paragraph(ref)

    path = OUT_DIR / "Sahaya_Literature_Review_Review1.docx"
    doc.save(path)
    return path


if __name__ == "__main__":
    a = build_architecture_doc()
    b = build_literature_review_doc()
    print(f"Created: {a}")
    print(f"Created: {b}")
