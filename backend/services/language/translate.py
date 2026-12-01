from __future__ import annotations

from backend.services.language.script_lid import normalize

PHRASES = {
    ("hi", "en"): {
        "मुझे बहुत तनाव हो रहा है": "I am feeling a lot of stress",
        "मुझे बहुत एंग्जायटी हो रही है": "I am feeling a lot of anxiety",
        "जीने का मन नहीं": "I do not feel like living",
        "मुझे बहुत चिंता हो रही है": "I am feeling a lot of worry",
    },
    ("kn", "en"): {
        "ನನಗೆ ತುಂಬಾ ಒತ್ತಡವಾಗುತ್ತಿದೆ": "I am feeling a lot of pressure",
        "ನನಗೆ ತುಂಬಾ ಒತ್ತಡ": "I am under a lot of pressure",
        "ಬದುಕೋಕೆ ಇಷ್ಟ ಇಲ್ಲ": "I do not want to live",
        "ನನಗೆ ತುಂಬಾ ಸಮಸ್ಯೆ ಇದೆ": "I have a big problem",
    },
    ("en", "hi"): {
        "i am feeling a lot of stress": "आप बहुत तनाव महसूस कर रहे हैं — मैं यहाँ जानकारी और सहारा देने के लिए हूँ।",
        "i am concerned about your safety": "आपकी सुरक्षा मेरे लिए महत्वपूर्ण है।",
    },
    ("en", "kn"): {
        "i am feeling a lot of stress": "ನೀವು ತುಂಬಾ ಒತ್ತಡ ಅನುಭವಿಸುತ್ತಿರುವಂತೆ ತೋರುತ್ತಿದೆ.",
        "i am concerned about your safety": "ನಿಮ್ಮ ಸುರಕ್ಷತೆ ಮುಖ್ಯ.",
    },
}

WORD_HI_EN = {
    "तनाव": "stress",
    "चिंता": "anxiety",
    "परेशान": "upset",
    "नहीं": "not",
    "मुझे": "i",
    "बहुत": "very",
}
WORD_KN_EN = {
    "ಒತ್ತಡ": "pressure",
    "ನನಗೆ": "i",
    "ತುಂಬಾ": "very",
    "ಸಮಸ್ಯೆ": "problem",
}


class PhraseTranslationProvider:
    """Offline fallback. IndicTrans2 provider is used when weights load."""

    name = "phrase_pivot"

    def translate(self, text: str, source: str, target: str) -> str:
        text_n = normalize(text)
        if source == target:
            return text_n
        table = PHRASES.get((source, target), {})
        lowered = text_n.lower()
        if text_n in table:
            return table[text_n]
        if lowered in table:
            return table[lowered]
        for src, dst in table.items():
            if src.lower() in lowered or lowered in src.lower():
                return dst
        if source == "hi" and target == "en":
            words = [WORD_HI_EN.get(tok, tok) for tok in text_n.split()]
            return " ".join(words)
        if source == "kn" and target == "en":
            words = [WORD_KN_EN.get(tok, tok) for tok in text_n.split()]
            return " ".join(words)
        return text_n
