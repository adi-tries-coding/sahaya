from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from app.services.language.catalog import FLORES_BY_CODE, get_language, is_supported

SCRIPT_RANGES = {
    "Deva": (0x0900, 0x097F),
    "Beng": (0x0980, 0x09FF),
    "Guru": (0x0A00, 0x0A7F),
    "Gujr": (0x0A80, 0x0AFF),
    "Orya": (0x0B00, 0x0B7F),
    "Taml": (0x0B80, 0x0BFF),
    "Telu": (0x0C00, 0x0C7F),
    "Knda": (0x0C80, 0x0CFF),
    "Mlym": (0x0D00, 0x0D7F),
    "Arab": (0x0600, 0x06FF),
    "Olck": (0x1C50, 0x1C7F),
    "Mtei": (0xABC0, 0xABFF),
}

SCRIPT_TO_LANG = {
    "Deva": "hi",
    "Beng": "bn",
    "Guru": "pa",
    "Gujr": "gu",
    "Taml": "ta",
    "Telu": "te",
    "Knda": "kn",
    "Mlym": "ml",
    "Orya": "or",
    "Arab": "ur",
    "Olck": "sat",
    "Mtei": "mni",
}

ROMAN_HINTS = {
    "hi": {
        "mujhe", "bahut", "nahi", "nahin", "hai", "hoon", "raha", "rahi", "pareshan",
        "udas", "jeene", "mann", "karta", "tension", "chinta", "dukhi", "akela",
        "thak", "neend", "pariksha", "ghar", "pariwar",
    },
    "kn": {
        "nanage", "tumba", "illa", "ide", "agtha", "agutide", "ottada", "ottadavaguttide",
        "badukoke", "ishta", "ottada",
    },
    "ta": {"enakku", "romba", "illai", "irukku", "kavalai"},
    "te": {"naku", "chala", "ledu", "undi", "tension"},
    "mr": {"mala", "khup", "nahi", "aahe", "kalji"},
    "bn": {"amar", "khub", "nai", "ache", "chinta"},
    "ml": {"enikku", "valare", "illa", "und", "stress"},
    "gu": {"mane", "bahu", "nathi", "che", "chinta"},
    "pa": {"mainu", "bahut", "nahi", "hai", "pareshan"},
    "or": {"mu", "bahut", "nahi", "achhi", "tension"},
    "as": {"mur", "bht", "nai", "ase", "tension"},
    "ur": {"mujhe", "bahut", "nahi", "hai", "pareshan", "udaas"},
}


@dataclass
class LanguageResult:
    language: str
    script: str
    romanized: bool
    confidence: float
    native_text: str
    english_text: str
    original_text: str = ""
    transliterated_text: str | None = None
    xlit_path: str = "none"
    mixed: bool = False
    reply_language: str = ""


def detect_script(text: str) -> str:
    counts: dict[str, int] = {}
    for ch in text:
        cp = ord(ch)
        for name, (lo, hi) in SCRIPT_RANGES.items():
            if lo <= cp <= hi:
                counts[name] = counts.get(name, 0) + 1
                break
        if 0xFB50 <= cp <= 0xFDFF or 0xFE70 <= cp <= 0xFEFF:
            counts["Arab"] = counts.get("Arab", 0) + 1
    if not counts:
        return "Latn"
    return max(counts, key=counts.get)


def in_target_script(text: str, lang: str) -> bool:
    if not text.strip():
        return False
    expected = get_language(lang).script
    if expected == "Latn":
        return detect_script(text) == "Latn"
    counts: dict[str, int] = {}
    for ch in text:
        cp = ord(ch)
        matched = False
        for name, (lo, hi) in SCRIPT_RANGES.items():
            if lo <= cp <= hi:
                counts[name] = counts.get(name, 0) + 1
                matched = True
                break
        if not matched and (0xFB50 <= cp <= 0xFDFF or 0xFE70 <= cp <= 0xFEFF):
            counts["Arab"] = counts.get("Arab", 0) + 1
    indic = sum(n for script, n in counts.items() if script != "Latn")
    if indic == 0:
        return False
    return counts.get(expected, 0) >= indic * 0.5


class LanguageIdProvider:
    def detect(self, text: str) -> LanguageResult:
        raise NotImplementedError


class HeuristicIndicLID(LanguageIdProvider):
    """Always-on LID: Unicode scripts + romanized lexicons. IndicLID wraps this."""

    def detect(self, text: str) -> LanguageResult:
        script = detect_script(text)
        if script != "Latn":
            lang = SCRIPT_TO_LANG.get(script, "hi")
            if script == "Deva":
                if any(m in text for m in ("आहे", "मला", "खूप")):
                    lang = "mr"
                elif any(m in text for m in ("छु", "छैन", "तपाईं")):
                    lang = "ne"
            elif script == "Beng":
                if any(m in text for m in ("আপুনি", "নহয়", "ইয়াত")):
                    lang = "as"
            elif script == "Arab":
                if any(m in text for m in ("آهيان", "توهان", "ڇا")):
                    lang = "sd"
            return LanguageResult(lang, script, False, 0.92, text, text)

        tokens = set(re.findall(r"[A-Za-z']+", text.lower()))
        if not tokens:
            return LanguageResult("en", "Latn", False, 0.4, text, text, original_text=text)

        hits = {lang: len(tokens & words) for lang, words in ROMAN_HINTS.items()}
        best = max(hits, key=hits.get)
        ratio = hits[best] / max(len(tokens), 1)
        if hits[best] >= 2 or ratio >= 0.3:
            return LanguageResult(
                best, "Latn", True, min(0.55 + ratio, 0.9), text, text, original_text=text
            )
        return LanguageResult(
            "en",
            "Latn",
            False,
            0.7,
            text,
            text,
            original_text=text,
            mixed=hits[best] == 1,
        )


class IndicLIDProvider(LanguageIdProvider):
    def __init__(self) -> None:
        self.fallback = HeuristicIndicLID()
        self._model = None

    def detect(self, text: str) -> LanguageResult:
        result = self.fallback.detect(text)
        try:
            from IndicLID import IndicLID  # type: ignore
        except Exception:
            return result
        try:
            if self._model is None:
                self._model = IndicLID()
            pred = self._model.predict([text])
            if pred:
                label = str(pred[0][0] if isinstance(pred[0], (list, tuple)) else pred[0])
                romanized = "rom" in label.lower() or "latin" in label.lower()
                lang = label.split("_")[0][:2]
                return LanguageResult(lang, result.script, romanized or result.romanized, 0.88, text, text)
        except Exception:
            return result
        return result


class TransliterationProvider:
    def roman_to_native(self, text: str, lang: str) -> str:
        raise NotImplementedError

    def native_to_roman(self, text: str, lang: str) -> str:
        raise NotImplementedError


HI_ROMAN = {
    "mujhe": "मुझे",
    "bahut": "बहुत",
    "hai": "है",
    "ho": "हो",
    "raha": "रहा",
    "rahi": "रही",
    "nahi": "नहीं",
    "nahin": "नहीं",
    "mann": "मन",
    "jeene": "जीने",
    "chinta": "चिंता",
    "pareshan": "परेशान",
    "udas": "उदास",
    "wajah": "वजह",
    "se": "से",
    "ki": "की",
    "ke": "के",
}
KN_ROMAN = {
    "nanage": "ನನಗೆ",
    "tumba": "ತುಂಬಾ",
    "illa": "ಇಲ್ಲ",
    "ide": "ಇದೆ",
    "badukoke": "ಬದುಕೋಕೆ",
    "ishta": "ಇಷ್ಟ",
    "agtha": "ಆಗ್ತಾ",
    "inda": "ಇಂದ",
    "ottada": "ಒತ್ತಡ",
}
TE_ROMAN = {
    "naku": "నాకు",
    "chala": "చాలా",
    "ledu": "లేదు",
    "undi": "ఉంది",
    "tension": "టెన్షన్",
}
XLIT_TABLES = {"hi": HI_ROMAN, "kn": KN_ROMAN, "te": TE_ROMAN}


KEEP_LATIN = {
    "i", "a", "an", "the", "and", "or", "to", "of", "in", "on", "for", "my", "me",
    "you", "we", "is", "am", "are", "was", "today", "after", "feel", "feeling",
    "college", "exam", "exams", "stress", "stressed", "problem", "python", "wifi",
    "ok", "okay", "yes", "no", "hello", "hey", "internals", "hostel", "lab",
}

NAME_RE = re.compile(r"^[A-Z][a-z]+$")


class IndicXlitProvider(TransliterationProvider):
    """Optional word-level transliteration. IndicXlit is trained on words, not sentences."""

    def __init__(self) -> None:
        self._engine = None
        self._rev = None
        self.last_path = "none"

    def _keep_latin(self, token: str) -> bool:
        key = token.lower().strip(".,!?;:'\"")
        if key in KEEP_LATIN:
            return True
        if NAME_RE.match(token):
            return True
        if any(ch.isdigit() for ch in token):
            return True
        return False

    def _lexicon_token(self, token: str, lang: str, reverse: bool) -> str | None:
        table = dict(XLIT_TABLES.get(lang, {}))
        if reverse:
            table = {v: k for k, v in table.items()}
        key = token.lower().strip(".,!?;:'\"")
        hit = table.get(key)
        if not hit:
            return None
        punct = token[len(token.rstrip(".,!?;:'\"")) :]
        return hit + punct

    def _choose_candidate(self, original: str, payload: object, lang: str) -> str:
        candidates: list[str] = []
        if isinstance(payload, dict):
            for value in payload.values():
                if isinstance(value, (list, tuple)):
                    candidates.extend(str(item) for item in value)
                elif value is not None:
                    candidates.append(str(value))
        elif isinstance(payload, (list, tuple)):
            candidates.extend(str(item) for item in payload)
        elif payload is not None:
            candidates.append(str(payload))
        native: list[tuple[int, str]] = []
        for item in candidates:
            clean = item.strip()
            if not clean or clean.lower() == original.lower():
                continue
            if in_target_script(clean, lang):
                native.append((sum(ch.isalpha() for ch in clean), clean))
        if not native:
            return original
        native.sort(reverse=True)
        return native[0][1]

    def _load(self, reverse: bool = False):
        from app.core.config import get_settings
        from app.services.language.xlit_ct2 import load_ct2_engine

        settings = get_settings()
        if not settings.load_indic_weights:
            return None
        official = None
        try:
            from ai4bharat.transliteration import XlitEngine  # type: ignore

            if reverse:
                if self._rev is None:
                    self._rev = XlitEngine(src_script_type="indic", beam_width=4)
                official = self._rev
            else:
                if self._engine is None:
                    self._engine = XlitEngine("hi,kn", beam_width=4)
                official = self._engine
        except Exception:
            official = None
        if official is not None:
            return official
        if reverse:
            if self._rev is None:
                self._rev = load_ct2_engine(settings.xlit_indic_en_path, reverse=True)
            return self._rev
        if self._engine is None:
            self._engine = load_ct2_engine(settings.xlit_en_indic_path, reverse=False)
        return self._engine

    def _engine_word(self, token: str, lang: str, reverse: bool) -> str | None:
        engine = self._load(reverse)
        if engine is None:
            return None
        try:
            if hasattr(engine, "translit_word"):
                payload = engine.translit_word(token, lang_code=lang, topk=4)
            else:
                payload = engine.translit_sentence(token, lang_code=lang)
            chosen = self._choose_candidate(token, payload, lang)
            return None if chosen == token else chosen
        except Exception:
            return None

    def _map_tokens(self, text: str, lang: str, reverse: bool) -> str:
        pieces = re.findall(r"\w+|[^\w]+", text, flags=re.UNICODE)
        out: list[str] = []
        used_engine = False
        for piece in pieces:
            if not re.search(r"[A-Za-z\u0900-\u0D7F]", piece):
                out.append(piece)
                continue
            if not reverse and self._keep_latin(piece):
                out.append(piece)
                continue
            lex = self._lexicon_token(piece, lang, reverse)
            if lex:
                out.append(lex)
                continue
            engine_hit = self._engine_word(piece, lang, reverse)
            if engine_hit:
                used_engine = True
                out.append(engine_hit)
                continue
            out.append(piece)
        self.last_path = "indicxlit" if used_engine else "lexicon"
        return "".join(out)

    def roman_to_native(self, text: str, lang: str) -> str:
        from app.core.config import get_settings

        if not get_settings().transliteration_enabled:
            self.last_path = "disabled"
            return text
        if not text.strip():
            self.last_path = "none"
            return text
        mapped = self._map_tokens(text, lang, False)
        if mapped == text:
            self.last_path = "unchanged"
        return mapped

    def native_to_roman(self, text: str, lang: str) -> str:
        from app.core.config import get_settings

        if not get_settings().transliteration_enabled:
            self.last_path = "disabled"
            return text
        return self._map_tokens(text, lang, True)


class TranslationProvider:
    def translate(self, text: str, source: str, target: str) -> str:
        raise NotImplementedError


INDIC_FLORES = dict(FLORES_BY_CODE)


class OllamaTranslateProvider(TranslationProvider):
    """Local open-weight translator when IndicTrans2 weights are not installed."""

    def translate(self, text: str, source: str, target: str) -> str:
        if source == target or not text.strip():
            return text
        try:
            import httpx
            from app.core.config import get_settings
        except Exception:
            return text
        settings = get_settings()
        src = get_language(source).name
        tgt = get_language(target).name
        payload = {
            "model": settings.llm_model or "mistral:latest",
            "stream": False,
            "keep_alive": "30m",
            "messages": [
                {
                    "role": "system",
                    "content": (
                        f"Translate from {src} to {tgt}. "
                        "Return only the translation. No quotes, notes, or extra words."
                    ),
                },
                {"role": "user", "content": text},
            ],
            "options": {"temperature": 0.1, "num_predict": 160, "num_ctx": 1024},
        }
        try:
            with httpx.Client(timeout=httpx.Timeout(45.0, connect=3.0)) as client:
                response = client.post(f"{settings.ollama_base_url.rstrip('/')}/api/chat", json=payload)
                response.raise_for_status()
                message = (response.json() or {}).get("message") or {}
                out = str(message.get("content") or "").strip()
        except Exception:
            return text
        if not out:
            return text
        if target != "en" and not in_target_script(out, target) and detect_script(out) == "Latn":
            return text if source != "en" else out
        return out


_FLORES_TO_SAN = {
    "kan_Knda": "kannada",
    "tam_Taml": "tamil",
    "tel_Telu": "telugu",
    "ben_Beng": "bengali",
    "guj_Gujr": "gujarati",
    "mal_Mlym": "malayalam",
    "ory_Orya": "oriya",
    "pan_Guru": "gurmukhi",
    "mlym": "malayalam",
}


def _sanscript_pair(flores: str) -> tuple[str, str] | None:
    scheme = _FLORES_TO_SAN.get(flores)
    if not scheme:
        return None
    try:
        from indic_transliteration import sanscript  # type: ignore
    except Exception:
        return None
    src = getattr(sanscript, scheme.upper(), scheme)
    return src, sanscript.DEVANAGARI


def _to_model_script(text: str, flores: str) -> str:
    pair = _sanscript_pair(flores)
    if not pair:
        return text
    src, deva = pair
    try:
        from indic_transliteration import sanscript  # type: ignore

        return sanscript.transliterate(text, src, deva)
    except Exception:
        return text


def _from_model_script(text: str, flores: str) -> str:
    pair = _sanscript_pair(flores)
    if not pair:
        return text
    src, deva = pair
    try:
        from indic_transliteration import sanscript  # type: ignore

        return sanscript.transliterate(text, deva, src)
    except Exception:
        return text


def _resolve_mt_dir(name: str) -> str:
    """Prefer an on-disk snapshot. Runtime still never downloads."""
    from app.core.config import BACKEND_DIR

    path = Path(name)
    if path.exists() and (path / "config.json").exists():
        return str(path)
    slug = name.split("/")[-1] if "/" in name else name
    local = BACKEND_DIR / "data" / "mt" / slug
    if (local / "config.json").exists():
        return str(local)
    return name


class IndicTrans2Provider(TranslationProvider):
    def __init__(self) -> None:
        self._indic_en = None
        self._en_indic = None
        self._processor = None
        self._processor_failed = False
        self._ollama = OllamaTranslateProvider()

    def _indic_processor(self):
        if self._processor_failed:
            return None
        if self._processor is not None:
            return self._processor
        try:
            try:
                from IndicTransToolkit.processor import IndicProcessor  # type: ignore
            except Exception:
                from IndicTransToolkit import IndicProcessor  # type: ignore
            self._processor = IndicProcessor(inference=True)
            return self._processor
        except Exception:
            self._processor_failed = True
            return None

    def _load_pair(self, direction: str):
        cached = self._indic_en if direction == "indic_en" else self._en_indic
        if cached is not None:
            return cached
        try:
            import torch
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer  # type: ignore
            from app.core.config import get_settings
        except Exception:
            return None, None
        settings = get_settings()
        if not settings.load_indic_weights:
            return None, None
        name = settings.translation_indic_en if direction == "indic_en" else settings.translation_en_indic
        source = _resolve_mt_dir(name)
        try:
            tok = AutoTokenizer.from_pretrained(source, trust_remote_code=True, local_files_only=True)
            model = AutoModelForSeq2SeqLM.from_pretrained(
                source,
                trust_remote_code=True,
                local_files_only=True,
                torch_dtype=torch.float32,
            )
            model.to("cpu")
            model.eval()
        except Exception:
            return None, None
        if tok is None or model is None:
            return None, None
        pair = (tok, model)
        if direction == "indic_en":
            self._indic_en = pair
        else:
            self._en_indic = pair
        return pair

    def _hf_translate(self, text: str, source: str, target: str) -> str | None:
        direction = "indic_en" if target == "en" else "en_indic"
        try:
            import torch

            tok, model = self._load_pair(direction)
            if tok is None or model is None:
                return None
            src = INDIC_FLORES.get(source, "eng_Latn")
            tgt = INDIC_FLORES.get(target, "eng_Latn")
            processor = self._indic_processor()
            if processor is not None:
                batch = processor.preprocess_batch([text], src_lang=src, tgt_lang=tgt)
            else:
                batch = [f"{src} {tgt} {_to_model_script(text, src)}"]
            encoded = tok(
                batch,
                return_tensors="pt",
                truncation=True,
                padding=True,
                max_length=256,
                return_attention_mask=True,
            )
            tensors = {key: value for key, value in encoded.items() if hasattr(value, "to")}
            with torch.inference_mode():
                out = model.generate(
                    **tensors,
                    num_beams=4,
                    max_length=256,
                    min_length=0,
                    use_cache=False,
                )
            decoded = tok.batch_decode(
                out, skip_special_tokens=True, clean_up_tokenization_spaces=True
            )
            if not decoded:
                return None
            if processor is not None:
                decoded = processor.postprocess_batch(decoded, lang=tgt)
                return str(decoded[0]).strip() if decoded else None
            return _from_model_script(str(decoded[0]).strip(), tgt)
        except Exception:
            return None

    def translate(self, text: str, source: str, target: str) -> str:
        if source == target or not text.strip():
            return text
        hf = self._hf_translate(text, source, target)
        if hf and hf.strip() and hf.strip() != text.strip():
            return hf.strip()
        # Ollama is fine for understanding Indic -> English. Do not use it
        # for English -> Indic; it produces broken literary garbage.
        if target == "en":
            return self._ollama.translate(text, source, target)
        return text


class LanguagePipeline:
    def __init__(
        self,
        lid: LanguageIdProvider | None = None,
        xlit: TransliterationProvider | None = None,
        mt: TranslationProvider | None = None,
    ) -> None:
        self.lid = lid or IndicLIDProvider()
        self.xlit = xlit or IndicXlitProvider()
        self.mt = mt or IndicTrans2Provider()

    def to_english_hub(self, text: str, language_override: str | None = None) -> LanguageResult:
        from app.core.config import get_settings

        detected = self.lid.detect(text)
        lang = detected.language
        romanized = detected.romanized
        if (
            language_override
            and is_supported(language_override)
            and language_override != "en"
            and detected.language == "en"
            and detected.confidence < 0.55
        ):
            lang = language_override
            romanized = False

        native = text
        xlit_path = "none"
        transliterated = None
        if not get_settings().transliteration_enabled:
            xlit_path = "disabled"
        elif lang == "en" and not getattr(detected, "mixed", False):
            xlit_path = "skipped_english"
        elif romanized and lang != "en":
            native = self.xlit.roman_to_native(text, lang) or text
            transliterated = native if native != text else None
            xlit_path = getattr(self.xlit, "last_path", "lexicon")
        elif getattr(detected, "mixed", False):
            native = self.xlit.roman_to_native(text, "hi")
            if native == text:
                native = self.xlit.roman_to_native(text, "kn")
            transliterated = native if native != text else None
            xlit_path = getattr(self.xlit, "last_path", "lexicon")

        english = text
        if lang != "en" and (romanized or in_target_script(native, lang)):
            english = self.mt.translate(native, lang, "en") or text
            if not english.strip():
                english = text
        return LanguageResult(
            lang,
            detected.script,
            romanized,
            detected.confidence,
            native,
            english,
            original_text=text,
            transliterated_text=transliterated,
            xlit_path=xlit_path,
            mixed=bool(getattr(detected, "mixed", False)),
        )

    def restore(self, draft: str, result: LanguageResult) -> str:
        target = result.language if is_supported(result.language) else "en"
        if target == "en":
            return draft
        if in_target_script(draft, target):
            if result.romanized:
                return self.xlit.native_to_roman(draft, target)
            return draft
        translated = self.mt.translate(draft, "en", target)
        if in_target_script(translated, target):
            if result.romanized:
                return self.xlit.native_to_roman(translated, target)
            return translated
        if result.romanized:
            return draft
        return translated or draft
