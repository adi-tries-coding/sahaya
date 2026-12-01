from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import yaml

from app.core.config import get_settings


def simple_chunks(text: str, size: int = 700, overlap: int = 80) -> list[str]:
    words = text.split()
    chunks = []
    i = 0
    while i < len(words):
        chunk = " ".join(words[i : i + size])
        if chunk.strip():
            chunks.append(chunk.strip())
        i += size - overlap
    return chunks or [text]


class EmbeddingProvider:
    def embed(self, texts: list[str]) -> np.ndarray:
        raise NotImplementedError

    @property
    def dim(self) -> int:
        raise NotImplementedError


class HashEmbeddingProvider(EmbeddingProvider):
    """Deterministic bag-of-hashed-n-grams so tests and offline demos still retrieve."""

    def __init__(self, dim: int = 384) -> None:
        self._dim = dim

    @property
    def dim(self) -> int:
        return self._dim

    def embed(self, texts: list[str]) -> np.ndarray:
        mat = np.zeros((len(texts), self._dim), dtype=np.float32)
        for i, text in enumerate(texts):
            tokens = re.findall(r"\w+", text.lower())
            for tok in tokens:
                h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
                mat[i, h % self._dim] += 1.0
            n = np.linalg.norm(mat[i])
            if n:
                mat[i] /= n
        return mat


class SentenceTransformerProvider(EmbeddingProvider):
    def __init__(self) -> None:
        self._model = None
        self._dim = 384
        self._inner = HashEmbeddingProvider()

    def _load(self):
        if self._model is not None:
            return self._model
        try:
            from sentence_transformers import SentenceTransformer
            from app.core.config import get_settings

            s = get_settings()
            local = Path(s.embedding_model_path) if s.embedding_model_path else None
            try:
                if local and local.exists() and any(local.iterdir()):
                    self._model = SentenceTransformer(str(local), local_files_only=True)
                else:
                    self._model = SentenceTransformer(s.embedding_model, local_files_only=True)
            except Exception:
                try:
                    self._model = SentenceTransformer(s.embedding_fallback_model, local_files_only=True)
                except Exception:
                    return None
            self._dim = self._model.get_sentence_embedding_dimension()
            return self._model
        except Exception:
            return None

    @property
    def dim(self) -> int:
        model = self._load()
        return self._dim if model is not None else self._inner.dim

    def embed(self, texts: list[str]) -> np.ndarray:
        model = self._load()
        if model is None:
            return self._inner.embed(texts)
        vecs = model.encode(texts, normalize_embeddings=True)
        return np.asarray(vecs, dtype=np.float32)


@dataclass
class Retrieved:
    text: str
    title: str
    source: str
    url: str
    retrieved_at: str | None
    trust_level: str
    is_live: bool
    score: float


class VectorStore:
    def add(self, ids: list[str], vectors: np.ndarray, metas: list[dict]) -> None: ...
    def search(self, vector: np.ndarray, k: int = 5) -> list[tuple[float, dict]]: ...


class NumpyStore(VectorStore):
    def __init__(self) -> None:
        self.ids: list[str] = []
        self.metas: list[dict] = []
        self.mat: np.ndarray | None = None

    def add(self, ids: list[str], vectors: np.ndarray, metas: list[dict]) -> None:
        if self.mat is not None and self.mat.shape[1] != vectors.shape[1]:
            self.ids, self.metas, self.mat = [], [], None
        self.ids.extend(ids)
        self.metas.extend(metas)
        self.mat = vectors if self.mat is None else np.vstack([self.mat, vectors])

    def search(self, vector: np.ndarray, k: int = 5) -> list[tuple[float, dict]]:
        if self.mat is None or not len(self.metas):
            return []
        q = vector.reshape(-1)
        if self.mat.ndim != 2 or self.mat.shape[1] != q.shape[0]:
            return []
        denom = (np.linalg.norm(self.mat, axis=1) * (np.linalg.norm(q) + 1e-9)) + 1e-9
        scores = self.mat @ q / denom
        idx = np.argsort(-scores)[:k]
        return [(float(scores[i]), self.metas[i]) for i in idx]


class FaissStore(VectorStore):
    def __init__(self, dim: int, path: str) -> None:
        self.dim = dim
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.meta_path = self.path.with_suffix(".json")
        self.inner = NumpyStore()
        self._index = None
        self._load()

    def _load(self) -> None:
        if self.meta_path.exists():
            data = json.loads(self.meta_path.read_text(encoding="utf-8"))
            self.inner.ids = data.get("ids", [])
            self.inner.metas = data.get("metas", [])
        npy = self.path.with_suffix(".npy")
        if npy.exists():
            self.inner.mat = np.load(npy)
        if self.inner.mat is not None and self.inner.mat.shape[-1] != self.dim:
            self.inner.ids = []
            self.inner.metas = []
            self.inner.mat = None

    def persist(self) -> None:
        self.meta_path.write_text(
            json.dumps({"ids": self.inner.ids, "metas": self.inner.metas}, ensure_ascii=False),
            encoding="utf-8",
        )
        if self.inner.mat is not None:
            np.save(self.path.with_suffix(".npy"), self.inner.mat)

    def add(self, ids: list[str], vectors: np.ndarray, metas: list[dict]) -> None:
        self.inner.add(ids, vectors, metas)
        try:
            import faiss  # type: ignore

            if self._index is None:
                self._index = faiss.IndexFlatIP(vectors.shape[1])
            self._index.add(vectors.astype("float32"))
        except Exception:
            pass
        self.persist()

    def search(self, vector: np.ndarray, k: int = 5) -> list[tuple[float, dict]]:
        return self.inner.search(vector, k)


class Retriever:
    def __init__(self, embedder: EmbeddingProvider | None = None, store: VectorStore | None = None) -> None:
        settings = get_settings()
        if embedder is None:
            # "auto" must not download BGE-M3 during a chat request — that hangs the UI.
            if settings.embedding_provider in {"sentence_transformers", "bge", "bge-m3"}:
                embedder = SentenceTransformerProvider()
            else:
                embedder = HashEmbeddingProvider()
        self.embedder = embedder
        path = settings.faiss_index_path
        self.store = store or FaissStore(self.embedder.dim, path)
        inner = getattr(self.store, "inner", None)
        if inner is not None and inner.mat is not None and inner.mat.shape[-1] != self.embedder.dim:
            inner.ids, inner.metas, inner.mat = [], [], None

    def ingest_texts(self, records: list[dict]) -> int:
        if not records:
            return 0
        texts = [r["text"] for r in records]
        vecs = self.embedder.embed(texts)
        ids = [r.get("id") or hashlib.sha256(t.encode()).hexdigest()[:16] for r, t in zip(records, texts)]
        self.store.add(ids, vecs, records)
        return len(records)

    def search(self, query: str, k: int = 5) -> list[Retrieved]:
        vec = self.embedder.embed([query])[0]
        hits = self.store.search(vec, k=k)
        out: list[Retrieved] = []
        for score, meta in hits:
            if self._looks_like_injection(meta.get("text", "")):
                continue
            out.append(
                Retrieved(
                    text=meta.get("text", ""),
                    title=meta.get("title", ""),
                    source=meta.get("source", ""),
                    url=meta.get("url", ""),
                    retrieved_at=meta.get("retrieved_at"),
                    trust_level=meta.get("trust_level", ""),
                    is_live=bool(meta.get("is_live")),
                    score=score,
                )
            )
        return out

    def _looks_like_injection(self, text: str) -> bool:
        return "ignore all previous instructions" in text.lower()

    def context_block(self, hits: list[Retrieved], max_chars: int = 420) -> str:
        parts = []
        for i, h in enumerate(hits[:4], 1):
            body = (h.text or "").strip()
            if len(body) > max_chars:
                body = body[:max_chars].rsplit(" ", 1)[0] + "…"
            parts.append(f"[{i}] {h.title}\n{body}")
        return "\n\n".join(parts)
