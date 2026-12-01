from app.services.chat.router import (
    CASUAL,
    COPING_INFORMATION,
    EMOTIONAL_SUPPORT,
    GREETING,
    KNOWLEDGE,
    RESOURCE_SEARCH,
    needs_llm,
    quick_reply,
    route_intent,
)


def test_greetings_skip_rag():
    assert route_intent("hey").intent == GREETING
    assert route_intent("hey").use_rag is False


def test_emotional_share_skips_rag():
    for text in (
        "I'm sad",
        "i dont have friends",
        "I'm lonely",
        "I'm tired",
        "Today was awful",
        "I feel alone",
        "college is stressing me out",
    ):
        route = route_intent(text)
        assert route.intent == EMOTIONAL_SUPPORT, text
        assert route.use_rag is False, text


def test_knowledge_enables_rag():
    assert route_intent("What is anxiety?").intent == KNOWLEDGE
    assert route_intent("What is anxiety?").use_rag is True
    assert route_intent("What are grounding techniques?").intent == COPING_INFORMATION
    assert route_intent("What are grounding techniques?").use_rag is True
    assert route_intent("Tell me about mental-health resources in India.").intent == RESOURCE_SEARCH
    assert route_intent("Tell me about mental-health resources in India.").use_rag is False


def test_crisis_overrides_router():
    route = route_intent("what is anxiety?", "crisis")
    assert route.intent == "CRISIS"
    assert route.use_rag is False


def test_casual_ack_skips_rag():
    assert route_intent("thanks").intent == CASUAL
    assert route_intent("ok").use_rag is False


def test_casual_topics_skip_rag():
    for text in (
        "do you know python?",
        "any good movies?",
        "tell me a joke",
        "I'm bored",
        "I got a job",
    ):
        route = route_intent(text)
        assert route.intent == CASUAL, text
        assert route.use_rag is False, text


def test_greetings_skip_the_llm():
    route = route_intent("hey")
    assert needs_llm(route) is False
    assert quick_reply(route, "en") == "Hey, what's up?"


def test_thanks_skips_the_llm():
    route = route_intent("thanks")
    assert needs_llm(route) is False
    assert quick_reply(route, "en") == "Yeah."
