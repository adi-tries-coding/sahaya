"""Fill CSE7102 Review-1 template for Sahaya mini project."""
from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

TEMPLATE = Path(r"C:\Users\Aditya\Downloads\Review-1 TEMPLATE_MINI PROJECT CSE7102.pptx")
OUTPUT = Path(r"C:\Users\Aditya\Downloads\Sahaya_Review-1_CSE7102.pptx")

# Personal fields left blank for the group to fill in
PANEL_NO = "515"
PROJECT_ID = "CSE7102-MP-2026-SAHAYA"
GITHUB_LINK = ""  # filled after repo is published
PROGRAM_NAME = "B.Tech Computer Science and Engineering"


def set_body(slide, text: str, font_size: int = 16) -> None:
    for shape in slide.shapes:
        if shape.is_placeholder and shape.placeholder_format.idx == 1 and shape.has_text_frame:
            tf = shape.text_frame
            tf.clear()
            lines = text.split("\n")
            for i, line in enumerate(lines):
                p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                p.text = line
                p.level = 0
                if p.runs:
                    p.runs[0].font.size = Pt(font_size)
            return
    raise RuntimeError("Body placeholder not found")


def clear_body(slide) -> None:
    for shape in slide.shapes:
        if shape.is_placeholder and shape.placeholder_format.idx == 1 and shape.has_text_frame:
            shape.text_frame.clear()
            return


def set_title(slide, text: str) -> None:
    for shape in slide.shapes:
        if shape.is_placeholder and shape.placeholder_format.idx == 0 and shape.has_text_frame:
            shape.text = text
            return
    raise RuntimeError("Title placeholder not found")


def fill_slide2(slide) -> None:
    for shape in slide.shapes:
        if shape.is_placeholder and shape.placeholder_format.idx == 0:
            shape.text = (
                "Sahaya: Open-Source Multilingual AI Mental Health\n"
                "Support Platform for India"
            )
        elif shape.is_placeholder and shape.placeholder_format.idx == 1:
            shape.text = f"Project ID:\n{PROJECT_ID}"
        elif shape.has_text_frame and "Under the Supervision" in shape.text:
            shape.text = (
                "Under the Supervision of,\n\n"
                "\n"
                "\n"
                "School of Computer Science and Engineering\n"
                "Presidency University"
            )
        elif shape.has_text_frame and "Name of the Program(s)" in shape.text:
            shape.text = (
                f"Name of the Program(s): {PROGRAM_NAME}\n"
                "Name of the HoD (Team Leader's): \n"
                "Name of the Program Project Coordinator (Team Leader's): \n"
                "Name of the School Project Coordinators: Mr. Muthuraju V"
            )
        elif shape.has_text_frame and "Panel No:" in shape.text:
            shape.text = f"Panel No: {PANEL_NO}"
        elif shape.has_table and shape.table.cell(0, 0).text == "Sl.No":
            for row in (1, 2, 3):
                shape.table.cell(row, 1).text = ""
                shape.table.cell(row, 2).text = ""


def _box(slide, left, top, width, height, text, fill_rgb=(230, 240, 255)):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = RGBColor(*fill_rgb)
    shape.line.color.rgb = RGBColor(40, 80, 140)
    tf = shape.text_frame
    tf.clear()
    p = tf.paragraphs[0]
    p.text = text
    p.alignment = PP_ALIGN.CENTER
    p.font.size = Pt(10)
    p.font.bold = True
    p.font.color.rgb = RGBColor(20, 40, 80)
    tf.word_wrap = True
    return shape


def _arrow(slide, x1, y1, x2, y2):
    conn = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, x1, y1, x2, y2)
    conn.line.color.rgb = RGBColor(60, 60, 60)
    conn.line.width = Pt(1.5)
    return conn


def add_architecture_diagram(slide) -> None:
    clear_body(slide)
    bw, bh = Inches(1.55), Inches(0.55)
    gap_x = Inches(0.18)
    row_y = [Inches(1.55), Inches(2.45), Inches(3.35), Inches(4.25)]
    start_x = Inches(0.55)

    row1 = [
        _box(slide, start_x + i * (bw + gap_x), row_y[0], bw, bh, label)
        for i, label in enumerate(
            ["User\n(Browser)", "Next.js\nFrontend", "FastAPI\nBackend"]
        )
    ]
    row2 = [
        _box(slide, start_x + i * (bw + gap_x), row_y[1], bw, bh, label, (255, 235, 235))
        for i, label in enumerate(
            ["Language\nPipeline", "Safety\nClassifier", "Crisis Handler\n(YAML)"]
        )
    ]
    row3 = [
        _box(slide, start_x + i * (bw + gap_x), row_y[2], bw, bh, label, (235, 255, 235))
        for i, label in enumerate(
            ["Intent\nRouter", "RAG\n(FAISS)", "Ollama LLM\n(Mistral)"]
        )
    ]
    row4 = [
        _box(slide, start_x + i * (bw + gap_x), row_y[3], bw, bh, label, (245, 245, 220))
        for i, label in enumerate(
            ["Output\nValidator", "SQLite\nStorage", "Wellness\nModules"]
        )
    ]

    for i in range(2):
        _arrow(
            slide,
            row1[i].left + row1[i].width,
            row1[i].top + row1[i].height / 2,
            row1[i + 1].left,
            row1[i + 1].top + row1[i + 1].height / 2,
        )

    mid_x = row1[1].left + row1[1].width / 2
    _arrow(slide, mid_x, row1[1].top + row1[1].height, mid_x, row2[1].top)

    for i in range(2):
        _arrow(
            slide,
            row2[i].left + row2[i].width,
            row2[i].top + row2[i].height / 2,
            row2[i + 1].left,
            row2[i + 1].top + row2[i + 1].height / 2,
        )

    mid_x2 = row2[1].left + row2[1].width / 2
    _arrow(slide, mid_x2, row2[1].top + row2[1].height, mid_x2, row3[1].top)

    for i in range(2):
        _arrow(
            slide,
            row3[i].left + row3[i].width,
            row3[i].top + row3[i].height / 2,
            row3[i + 1].left,
            row3[i + 1].top + row3[i + 1].height / 2,
        )

    mid_x3 = row3[1].left + row3[1].width / 2
    _arrow(slide, mid_x3, row3[1].top + row3[1].height, mid_x3, row4[1].top)

    legend = slide.shapes.add_textbox(Inches(5.4), Inches(1.55), Inches(7.5), Inches(3.2))
    tf = legend.text_frame
    tf.word_wrap = True
    tf.text = (
        "Data flow summary:\n"
        "1. User message enters via Next.js and FastAPI.\n"
        "2. Language detect, transliterate, and translate run first.\n"
        "3. Safety check on original and English text.\n"
        "4. Crisis path returns verified helplines (no LLM).\n"
        "5. Normal path: router -> optional RAG -> local LLM.\n"
        "6. Output validated, stored, and streamed to user."
    )
    for p in tf.paragraphs:
        p.font.size = Pt(11)


def add_gantt_table(slide) -> None:
    rows, cols = 7, 6
    left, top, width, height = Inches(0.6), Inches(1.6), Inches(12.0), Inches(4.8)
    table = slide.shapes.add_table(rows, cols, left, top, width, height).table

    headers = ["Phase / Task", "Jun 2026", "Jul 2026", "Aug 2026", "Sep 2026", "Oct 2026"]
    data = [
        ["Requirements, literature survey, problem definition", "Done", "", "", "", ""],
        ["System design, architecture, tech stack selection", "Done", "Done", "", "", ""],
        ["Backend (FastAPI, auth, SQLite, safety layer)", "", "Done", "Done", "", ""],
        ["NLP pipeline, RAG, Ollama LLM integration", "", "", "Done", "Done", ""],
        ["Frontend (Next.js), chat UI, tools & journal", "", "", "Done", "Done", ""],
        ["Testing, evaluation suite, Review-1 documentation", "", "", "Done", "In progress", ""],
    ]

    for c, h in enumerate(headers):
        table.cell(0, c).text = h
    for r, row in enumerate(data, start=1):
        for c, val in enumerate(row):
            table.cell(r, c).text = val


def github_slide_text() -> str:
    if GITHUB_LINK:
        return (
            f"Github Link:\n{GITHUB_LINK}\n\n"
            "Repository includes: FastAPI backend, Next.js frontend, safety configs, "
            "RAG knowledge base, tests, and setup documentation."
        )
    return (
        "Github Link:\n\n\n\n"
        "Repository includes: FastAPI backend, Next.js frontend, safety configs, "
        "RAG knowledge base, tests, and setup documentation.\n\n"
        "Public GitHub link to be added after repository is published."
    )


def main() -> None:
    prs = Presentation(str(TEMPLATE))
    fill_slide2(prs.slides[1])

    set_title(prs.slides[3], "Problem Statement Number: MP-01")
    set_body(
        prs.slides[3],
        "Category (Hardware / Software / Both): Software\n\n"
        "Problem Description:\n"
        "Mental health distress is rising in India, but access to affordable, language-inclusive "
        "support remains limited. Many existing chatbots are English-only, scripted, or depend on "
        "paid cloud APIs. Students and low-resource users need a zero-cost assistant that understands "
        "Indian languages (including Hinglish and romanized Indic text), responds safely without "
        "diagnosing, and surfaces verified helplines during crisis.\n\n"
        "Difficulty Level: Medium to High\n"
        "(Multilingual NLP, local LLM deployment, hybrid safety pipeline, full-stack web app)",
    )

    set_body(prs.slides[4], github_slide_text())
    for shape in prs.slides[4].shapes:
        if shape.has_text_frame and "The Github link provided should have public access" in shape.text:
            if not shape.is_placeholder:
                shape.text = ""

    set_body(
        prs.slides[5],
        "About the project:\n\n"
        "Sahaya is an open-source, self-hosted multilingual mental health support platform focused on "
        "users in India. It is a support and information assistant, not a clinician or emergency service.\n\n"
        "Key features built in Review-1:\n"
        "• User sign-up / sign-in with JWT-secured sessions\n"
        "• Multilingual chat (English, Hindi, Kannada + romanized/code-mixed input)\n"
        "• Hybrid crisis detection with verified Tele-MANAS (14416) and KIRAN helplines\n"
        "• Conditional RAG for education/coping content with source citations\n"
        "• Local LLM via Ollama (Mistral) for zero recurring API cost\n"
        "• Wellness tools: breathing timer, grounding exercise, mood check-in, private journal\n"
        "• Streaming chat UI with conversation history",
    )

    set_body(
        prs.slides[6],
        "Discussion of papers referred (first 5; short notes, not full copies):\n\n"
        "[1] Abd-Alrazaq et al. (2020) — mental-health chatbots must stay non-diagnostic and safety-first.\n"
        "[2] Fitzpatrick et al. (2017), Woebot — short automated dialogue can support young adults.\n"
        "[3] Goyal et al. (2023), IndicTrans2 — open Indian-language translation for restoring replies.\n"
        "[4] Kumar et al. (2022), IndicLID — language ID for romanized Indic / Hinglish input.\n"
        "[5] Lewis et al. (2020), RAG — retrieve curated facts instead of inventing helplines.\n\n"
        "Sahaya uses these ideas in its pipeline. Paper text is not reproduced here.",
        font_size=16,
    )

    add_architecture_diagram(prs.slides[7])

    set_body(
        prs.slides[8],
        "Expected output from this project:\n\n"
        "1. Working web application with registration, login, and authenticated chat dashboard.\n"
        "2. Multilingual conversational support that mirrors user language (native script, English, "
        "romanized Hindi/Kannada, code-mixing).\n"
        "3. Crisis-aware responses with official Indian helpline numbers (no model-generated numbers).\n"
        "4. RAG-backed educational replies with visible sources for stress, sleep, anxiety, help-seeking.\n"
        "5. Local, open-source LLM inference with no paid third-party API dependency.\n"
        "6. Wellness modules: breathing, grounding, mood tracking, encrypted journal entries.\n"
        "7. Automated test suite (74+ tests) covering routing, safety, API, and conversation quality.\n"
        "8. Documentation for setup, architecture, safety policy, and evaluation methodology.",
    )

    set_body(
        prs.slides[9],
        "Software and Hardware Requirements:\n\n"
        "Software:\n"
        "• OS: Windows 10/11 or Linux\n"
        "• Python 3.11+, Node.js 20 LTS, Ollama\n"
        "• Backend: FastAPI, SQLAlchemy, SQLite (dev) / PostgreSQL (prod)\n"
        "• Frontend: Next.js 15, React, Tailwind CSS, next-intl\n"
        "• AI/NLP: Ollama (Mistral), heuristic LID, optional IndicTrans2/IndicXlit/BGE-M3/FAISS\n"
        "• Security: JWT httpOnly cookies, bcrypt, rate limiting, output validation\n\n"
        "Hardware (development/demo):\n"
        "• CPU: 4+ cores recommended\n"
        "• RAM: 16 GB recommended (8 GB minimum with smaller LLM)\n"
        "• GPU: Optional 4-8 GB VRAM for faster local LLM inference\n"
        "• Storage: ~10 GB for models, dependencies, and knowledge base",
    )

    set_body(
        prs.slides[10],
        "Modules completed for Review-1:\n\n"
        "• Authentication & user session management\n"
        "• Chat orchestrator with intent routing and quick replies (greetings/thanks)\n"
        "• Multilingual language pipeline with English-hub processing\n"
        "• Crisis detection and YAML-based helpline responses\n"
        "• Conditional RAG retrieval with citation metadata\n"
        "• Ollama LLM integration with streaming SSE responses\n"
        "• Frontend courtyard UI, conversation list, tools, journal, mood pages\n"
        "• Evaluation and pytest-based regression tests\n\n"
        "Methodology: Agile iterative development with requirement analysis, modular backend services, "
        "frontend integration, safety-first testing, and documentation for viva/review.",
    )

    add_gantt_table(prs.slides[11])

    set_body(
        prs.slides[12],
        "APA citations (first 5 only):\n\n"
        "Abd-Alrazaq, A., Alajlani, M., Alhuwail, D., et al. (2020). An overview of chatbot-based "
        "mobile mental health apps. JMIR mHealth and uHealth, 8(7), e16737.\n\n"
        "Fitzpatrick, K. K., Darcy, A., & Vierhile, M. (2017). Delivering CBT to young adults with "
        "symptoms of depression using a fully automated conversational agent. JMIR Mental Health, 4(2), e7785.\n\n"
        "Goyal, N., Gao, J., Chaudhary, A., et al. (2023). The IndicTrans2 translation framework. "
        "Proceedings of ACL 2023.\n\n"
        "Kumar, A., Prabhu, A., Joshi, A., et al. (2022). IndicLID: A corpus and model for language "
        "identification of romanized Indic text. LREC 2022.\n\n"
        "Lewis, P., Perez, E., Piktus, A., et al. (2020). Retrieval-augmented generation for "
        "knowledge-intensive NLP tasks. Advances in Neural Information Processing Systems, 33.",
        font_size=14,
    )

    prs.save(str(OUTPUT))
    print(f"Saved: {OUTPUT}")


if __name__ == "__main__":
    main()
