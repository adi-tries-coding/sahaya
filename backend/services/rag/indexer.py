from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from backend.core.config import get_settings


@dataclass
class Chunk:
    chunk_id: str
    text: str
    title: str
    source: str
    url: str
    category: str
    language: str
    trust_level: str
    retrieved_at: str | None
    content_hash: str


class EmbeddingProvider(Protocol):
    dim: int

    def embed(self, texts: list[str]) -> np.ndarray: ...


class TfidfEmbeddingProvider:
    """Local TF-IDF embeddings so RAG works at ₹0 without downloading BGE-M3."""

    def __init__(self) -> None:
        self.vectorizer = TfidfVectorizer(max_features=1024, ngram_range=(1, 2))
        self.dim = 1024
        self._fitted = False

    def fit(self, texts: list[str]) -> None:
        if texts:
            self.vectorizer.fit(texts)
            self._fitted = True
            self.dim = len(self.vectorizer.get_feature_names_out())

    def embed(self, texts: list[str]) -> np.ndarray:
        if not self._fitted:
            self.fit(texts)
        matrix = self.vectorizer.transform(texts)
        dense = matrix.toarray().astype("float32")
        if dense.shape[1] < self.dim:
            pad = np.zeros((dense.shape[0], self.dim - dense.shape[1]), dtype="float32")
            dense = np.hstack([dense, pad])
        elif dense.shape[1] > self.dim:
            dense = dense[:, : self.dim]
        norms = np.linalg.norm(dense, axis=1, keepdims=True) + 1e-9
        return dense / norms


class BGEM3Provider:
    def __init__(self) -> None:
        self._model = None
        self.dim = 1024
        try:
            from sentence_transformers import SentenceTransformer  # type: ignore

            self._model = SentenceTransformer(get_settings().embedding_model)
            self.dim = int(self._model.get_sentence_embedding_dimension())
        except Exception:
            self._model = None

    def embed(self, texts: list[str]) -> np.ndarray:
        if self._model is None:
            raise RuntimeError("bge-m3 unavailable")
        vectors = self._model.encode(texts, normalize_embeddings=True)
        return np.asarray(vectors, dtype="float32")


class VectorStore(Protocol):
    def upsert(self, chunks: list[Chunk], vectors: np.ndarray) -> None: ...

    def search(self, vector: np.ndarray, k: int = 5) -> list[tuple[Chunk, float]]: ...


class NumpyStore:
    def __init__(self) -> None:
        self.vectors: np.ndarray | None = None
        self.chunks: list[Chunk] = []

    def upsert(self, chunks: list[Chunk], vectors: np.ndarray) -> None:
        self.chunks = chunks
        self.vectors = vectors.astype("float32")
        settings = get_settings()
        Path(settings.faiss_meta_path).parent.mkdir(parents=True, exist_ok=True)
        payload = [asdict(chunk) for chunk in chunks]
        Path(settings.faiss_meta_path).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        np.save(str(Path(settings.faiss_index_path).with_suffix(".npy")), self.vectors)

    def load(self) -> bool:
        settings = get_settings()
        meta = Path(settings.faiss_meta_path)
        npy = Path(settings.faiss_index_path).with_suffix(".npy")
        if not meta.exists() or not npy.exists():
            return False
        self.chunks = [Chunk(**item) for item in json.loads(meta.read_text(encoding="utf-8"))]
        self.vectors = np.load(str(npy))
        return True

    def search(self, vector: np.ndarray, k: int = 5) -> list[tuple[Chunk, float]]:
        if self.vectors is None or not len(self.chunks):
            return []
        q = vector.reshape(1, -1)
        q = q / (np.linalg.norm(q) + 1e-9)
        scores = (self.vectors @ q.T).ravel()
        order = np.argsort(-scores)[:k]
        return [(self.chunks[i], float(scores[i])) for i in order]


FRONT_MATTER = re.compile(r"^---\n(.*?)\n---\n(.*)$", re.S)


def parse_knowledge_file(path: Path) -> Chunk | None:
    raw = path.read_text(encoding="utf-8")
    match = FRONT_MATTER.match(raw)
    if not match:
        return None
    meta: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip()
    body = match.group(2).strip()
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    return Chunk(
        chunk_id=meta.get("id", path.stem),
        text=body,
        title=meta.get("title", path.stem),
        source=meta.get("source", "curated"),
        url=meta.get("url", ""),
        category=meta.get("category", "education"),
        language=meta.get("language", "en"),
        trust_level=meta.get("trust_level", "curated"),
        retrieved_at=None,
        content_hash=digest,
    )


def load_knowledge_chunks() -> list[Chunk]:
    folder = Path(get_settings().knowledge_dir)
    chunks: list[Chunk] = []
    if not folder.exists():
        return chunks
    for path in sorted(folder.glob("*.md")):
        chunk = parse_knowledge_file(path)
        if chunk:
            chunks.append(chunk)
    live_dir = Path(get_settings().ingestion_cache_dir) / "documents"
    if live_dir.exists():
        for path in sorted(live_dir.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            chunks.append(
                Chunk(
                    chunk_id=data["chunk_id"],
                    text=data["text"],
                    title=data["title"],
                    source=data["source"],
                    url=data.get("url", ""),
                    category=data.get("category", "statistics"),
                    language=data.get("language", "en"),
                    trust_level=data.get("trust_level", "official"),
                    retrieved_at=data.get("retrieved_at"),
                    content_hash=data.get("content_hash", ""),
                )
            )
    return chunks


_embedder: TfidfEmbeddingProvider | None = None
_store: NumpyStore | None = None


def get_embedder() -> TfidfEmbeddingProvider:
    global _embedder
    if _embedder is None:
        settings = get_settings()
        if settings.embedding_provider == "bge":
            try:
                _embedder = BGEM3Provider()  # type: ignore[assignment]
            except Exception:
                _embedder = TfidfEmbeddingProvider()
        else:
            _embedder = TfidfEmbeddingProvider()
    return _embedder  # type: ignore[return-value]


def get_store() -> NumpyStore:
    global _store
    if _store is None:
        _store = NumpyStore()
        _store.load()
    return _store


def ensure_index() -> None:
    store = get_store()
    chunks = load_knowledge_chunks()
    if not chunks:
        return
    if store.chunks and len(store.chunks) == len(chunks):
        return
    embedder = get_embedder()
    texts = [c.text for c in chunks]
    if isinstance(embedder, TfidfEmbeddingProvider):
        embedder.fit(texts)
    vectors = embedder.embed(texts)
    store.upsert(chunks, vectors)


def retrieve(query: str, k: int | None = None) -> list[tuple[Chunk, float]]:
    ensure_index()
    embedder = get_embedder()
    store = get_store()
    vector = embedder.embed([query])[0]
    return store.search(vector, k or get_settings().rag_top_k)


def format_retrieved(hits: list[tuple[Chunk, float]]) -> str:
    blocks = []
    for chunk, score in hits:
        live = f" retrieved_at={chunk.retrieved_at}" if chunk.retrieved_at else " (curated, not live)"
        blocks.append(
            f"[{chunk.title} | {chunk.source} | score={score:.2f}{live}]\n{chunk.text}"
        )
    return "\n\n".join(blocks)


def hits_to_sources(hits: list[tuple[Chunk, float]]) -> list[dict]:
    out = []
    for chunk, _ in hits:
        out.append(
            {
                "title": chunk.title,
                "source": chunk.source,
                "url": chunk.url,
                "retrieved_at": chunk.retrieved_at,
                "trust_level": chunk.trust_level,
            }
        )
    return out
