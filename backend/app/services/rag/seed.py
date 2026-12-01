from pathlib import Path

from app.core.config import get_settings
from app.services.rag.retriever import Retriever, simple_chunks


def load_seed_into(retriever: Retriever) -> int:
    kb = Path(get_settings().kb_path)
    if not kb.exists():
        return 0
    records = []
    for path in sorted(kb.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        title = text.splitlines()[0].lstrip("# ").strip() if text else path.stem
        for i, chunk in enumerate(simple_chunks(text, size=180, overlap=30)):
            records.append(
                {
                    "id": f"{path.stem}-{i}",
                    "text": chunk,
                    "title": title,
                    "source": "Sahaya curated education corpus",
                    "url": "",
                    "retrieved_at": None,
                    "trust_level": "curated_evidence",
                    "is_live": False,
                    "category": "education",
                    "language": "en",
                }
            )
    return retriever.ingest_texts(records)
