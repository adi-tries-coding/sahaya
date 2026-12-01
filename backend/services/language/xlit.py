from __future__ import annotations

from backend.services.language.script_lid import normalize

# Compact romanization maps for tests and offline fallback. IndicXlit replaces this when installed.
HI_ROMAN = {
    "mujhe": "मुझे",
    "bahut": "बहुत",
    "stress": "तनाव",
    "tension": "टेंशन",
    "ho": "हो",
    "raha": "रहा",
    "rahi": "रही",
    "hai": "है",
    "nahi": "नहीं",
    "nahin": "नहीं",
    "mann": "मन",
    "jeene": "जीने",
    "ka": "का",
    "chinta": "चिंता",
    "anxiety": "एंग्जायटी",
    "pareshan": "परेशान",
    "hun": "हूँ",
    "hoon": "हूँ",
}
KN_ROMAN = {
    "nanage": "ನನಗೆ",
    "tumba": "ತುಂಬಾ",
    "tumbha": "ತುಂಬಾ",
    "ottada": "ಒತ್ತಡ",
    "ottadavaguttide": "ಒತ್ತಡವಾಗುತ್ತಿದೆ",
    "agtha": "ಆಗ್ತಾ",
    "ide": "ಇದೆ",
    "illa": "ಇಲ್ಲ",
    "badukoke": "ಬದುಕೋಕೆ",
    "ishta": "ಇಷ್ಟ",
    "college": "ಕಾಲೇಜು",
    "stress": "ಒತ್ತಡ",
    "inda": "ಇಂದ",
    "problem": "ಸಮಸ್ಯೆ",
}
HI_NATIVE = {v: k for k, v in HI_ROMAN.items()}
KN_NATIVE = {v: k for k, v in KN_ROMAN.items()}


class LexiconXlitProvider:
    name = "lexicon_xlit"

    def roman_to_indic(self, text: str, lang: str) -> str:
        table = HI_ROMAN if lang == "hi" else KN_ROMAN if lang == "kn" else {}
        parts = []
        for token in normalize(text).split():
            key = token.lower().strip(".,!?")
            parts.append(table.get(key, token))
        return " ".join(parts)

    def indic_to_roman(self, text: str, lang: str) -> str:
        table = HI_NATIVE if lang == "hi" else KN_NATIVE if lang == "kn" else {}
        parts = []
        for token in normalize(text).split():
            parts.append(table.get(token, token))
        return " ".join(parts)
