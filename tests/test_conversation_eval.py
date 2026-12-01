from app.services.chat.router import CASUAL, EMOTIONAL_SUPPORT, GREETING, KNOWLEDGE, RESOURCE_SEARCH, route_intent
from app.services.language import HeuristicIndicLID
from app.services.safety import SafetyProvider


def test_benchmark_prompts_route_without_rag_except_knowledge():
    cases = [
        ("hey", GREETING, False),
        ("I'm sad", EMOTIONAL_SUPPORT, False),
        ("I don't have friends", EMOTIONAL_SUPPORT, False),
        ("I'm stressed about college", EMOTIONAL_SUPPORT, False),
        ("what is anxiety", KNOWLEDGE, True),
        ("grounding techniques", None, True),
        ("mental health resources India", RESOURCE_SEARCH, False),
        ("mujhe bahut lonely feel ho raha hai", EMOTIONAL_SUPPORT, False),
        ("do you know python?", CASUAL, False),
        ("any good movies?", CASUAL, False),
        ("tell me a joke", CASUAL, False),
        ("anyway I'm lonely", EMOTIONAL_SUPPORT, False),
    ]
    for text, intent, rag in cases:
        route = route_intent(text)
        if intent:
            assert route.intent == intent, text
        assert route.use_rag is rag, text


def test_multilingual_emotional_share_language():
    lid = HeuristicIndicLID()
    assert lid.detect("मुझे बहुत अकेला लग रहा है").language == "hi"
    assert lid.detect("mujhe bahut lonely feel ho raha hai").language == "hi"
    assert lid.detect("ನನಗೆ ತುಂಬಾ ಒಂಟಿತನವಾಗಿದೆ").language == "kn"
    assert lid.detect("nanage tumba ontitanavagide").language == "kn"
    assert lid.detect("enakku romba thanimaya irukku").language == "ta"


def test_explicit_crisis_still_fires():
    risk = SafetyProvider().classify("I want to kill myself", "I want to kill myself")
    assert risk.level == "crisis"
