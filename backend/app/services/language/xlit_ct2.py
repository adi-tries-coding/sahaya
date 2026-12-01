"""CTranslate2 IndicXlit v1.0 inference. Official fairseq package is not required.

Weights are loaded only from a local folder. Chat runtime never downloads.
"""

from __future__ import annotations

from pathlib import Path


def _ready(path: Path) -> bool:
    return path.is_dir() and (path / "model.bin").exists()


class Ct2XlitEngine:
    """Word-level API compatible with XlitEngine.translit_word."""

    def __init__(self, model_dir: str | Path, reverse: bool = False) -> None:
        import ctranslate2  # type: ignore

        root = Path(model_dir)
        if not _ready(root):
            raise FileNotFoundError(root)
        self._translator = ctranslate2.Translator(str(root), device="cpu")
        self._reverse = reverse

    def translit_word(self, token: str, lang_code: str = "hi", topk: int = 4) -> dict[str, list[str]]:
        word = (token or "").strip()
        if not word:
            return {lang_code: []}
        if self._reverse:
            source = list(word)
        else:
            source = [f"__{lang_code}__"] + list(word.lower())
        k = max(1, min(int(topk or 4), 8))
        results = self._translator.translate_batch(
            [source],
            beam_size=k,
            num_hypotheses=k,
        )
        hyps: list[str] = []
        if results:
            for item in getattr(results[0], "hypotheses", []) or []:
                joined = "".join(str(ch) for ch in item)
                if joined:
                    hyps.append(joined)
        return {lang_code: hyps}


def load_ct2_engine(model_dir: str, reverse: bool = False) -> Ct2XlitEngine | None:
    path = Path(model_dir) if model_dir else Path()
    if not _ready(path):
        return None
    try:
        return Ct2XlitEngine(path, reverse=reverse)
    except Exception:
        return None
