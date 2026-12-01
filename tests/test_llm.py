from app.services.llm.provider import OllamaProvider, is_thinking_model, strip_thinking
from app.services.safety import SafetyProvider

LEAKED_THINKING = """
We are starting a conversation. The user said "hello". I need to greet them and invite them to share, as per the instructions. I should be warm, conversational, and not dump disclaimers unless they ask about what I am or it's clinical.

Important: Do not mention sources, citations, etc. Just be natural.

Let me think of a friendly, short response that invites sharing without pressure.

Example: "Hello! How are you today? I'm here to listen if you'd like to share."

But the instructions say: "Answer what the user actually said". They said "hello", so I should respond appropriately.

Also, the user is in India, so I should be culturally sensitive. But since it's a simple greeting, I can keep it universal.

Let me craft a response that is warm and inviting.

Response idea: "Hello! It's good to see you. How can I support you today?"

But the instructions say: short, natural sentences. So I can make it even shorter.

Another idea: "Hi there! What's on your mind today?"

But the user said "hello", so I can say: "Hello! How can I help you?"

Wait, the instructions say: "If they say hi, greet them and invite them to share."

So I'll do: "Hello! How are you feeling today? I'm here"
"""


def test_strips_think_tags():
    raw = "<think>planning the greeting</think>\nHello. What is on your mind?"
    assert strip_thinking(raw) == "Hello. What is on your mind?"


def test_strips_unclosed_think_block():
    raw = "<think>still reasoning about the user\nHello there."
    assert strip_thinking(raw) == ""


def test_ignores_thinking_field_on_ollama_payload():
    text = OllamaProvider._clean(
        {
            "message": {
                "role": "assistant",
                "content": "Hello. I'm here to listen.",
                "thinking": "The user said hello. I should greet them as per the instructions.",
            }
        }
    )
    assert text == "Hello. I'm here to listen."
    assert "instructions" not in text.lower()


def test_leaked_qwen_reasoning_is_not_shown():
    cleaned = strip_thinking(LEAKED_THINKING)
    assert "let me think" not in cleaned.lower()
    assert "as per the instructions" not in cleaned.lower()
    assert "response idea" not in cleaned.lower()
    assert cleaned
    assert "hello" in cleaned.lower()


SAD_LEAK = """
We are in a conversation where the user says "hey im sad" and then adds "/no_think".
As Sahaya, I am a warm conversational support companion for people in India.
I must not diagnose, but I can gently educate without clinical terms.
The user is expressing sadness, so I should respond with empathy and warmth.
The "/no_think" might be an instruction from the user to avoid thinking about something?

Steps for response:
1. Greet and acknowledge their sadness.
2. Offer gentle support without being pushy.

Draft response:
"Hey there. I'm sorry to hear you're feeling sad. It's okay to feel this way sometimes. Would you like to talk about what's on your mind?"

Why this works:
- Starts with a greeting and acknowledgment.
"""


def test_sad_leak_keeps_only_the_spoken_reply():
    cleaned = strip_thinking(SAD_LEAK)
    assert "/no_think" not in cleaned.lower()
    assert "as sahaya" not in cleaned.lower()
    assert "draft response" not in cleaned.lower()
    assert "sorry to hear you're feeling sad" in cleaned.lower()


def test_friends_monologue_is_not_shown():
    raw = """Okay, the user just said "i dont have friends". Hmm, they're sharing something deeply personal and vulnerable here.

First, I need to remember my role: warm companion, not a therapist. They're clearly feeling isolated - that's heavy for someone in India where social ties are crucial. But I mustn't diagnose or push solutions.

What they need right now is validation, not advice. The phrase "i dont have friends" carries so much weight.
I should avoid clinical terms completely. Instead, mirror their words gently: "It's okay to feel this way". The key is to let them know they're not alone in feeling this, without promising friendship or"""
    cleaned = strip_thinking(raw)
    assert "okay, the user" not in cleaned.lower()
    assert "first, i need" not in cleaned.lower()
    assert "what they need right now" not in cleaned.lower()
    assert cleaned.lower().strip() != "i dont have friends"


def test_citation_footer_is_stripped():
    raw = (
        "That sounds really lonely.\n"
        "like the public-health coping ideas I mentioned earlier\n\n"
        "Notes used: Sleep and burnout · Low mood, grief, and loneliness"
    )
    from app.services.llm.provider import strip_citation_leak

    cleaned = strip_citation_leak(raw)
    assert "notes used" not in cleaned.lower()
    assert "public-health" not in cleaned.lower()
    assert "lonely" in cleaned.lower()


def test_qwen3_is_a_thinking_model_and_mistral_is_not():
    assert is_thinking_model("qwen3:4b") is True
    assert is_thinking_model("qwen3:8b") is True
    assert is_thinking_model("mistral:latest") is False


def test_qwen3_payload_disables_think_and_caps_predict(monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setenv("LLM_THINK", "off")
    monkeypatch.setenv("LLM_NUM_PREDICT", "256")
    get_settings.cache_clear()
    provider = OllamaProvider("http://127.0.0.1:11434", "qwen3:4b", "mistral:latest")
    payload = provider._chat_payload("qwen3:4b", [{"role": "user", "content": "hi"}], "EMOTIONAL_SUPPORT")
    assert payload["think"] is False
    assert payload["options"]["num_predict"] == 72
    assert payload["options"]["num_ctx"] <= 2048
    mistral = provider._chat_payload("mistral:latest", [{"role": "user", "content": "hi"}], "CASUAL")
    assert "think" not in mistral
    get_settings.cache_clear()


def test_empty_ollama_generation_is_not_echo_yeah(monkeypatch):
    provider = OllamaProvider("http://127.0.0.1:11434", "qwen3:4b", "mistral:latest")
    monkeypatch.setattr(provider, "iter_generate", lambda *args, **kwargs: iter(()))
    result = provider.generate("ugh everything is just annoying today")
    assert "yeah?" not in result.text.lower()
    assert "missed that" in result.text.lower()
    assert result.fallback_used is True


def test_system_prompt_is_versioned_and_not_a_length_straitjacket():
    from app.services.llm.provider import PROMPT_VERSION, SYSTEM_PROMPT

    assert PROMPT_VERSION == "sahaya_v1.1"
    assert "never invent a previous statement" in SYSTEM_PROMPT.lower()
    assert "not a doctor" in SYSTEM_PROMPT.lower()
    assert "one or two short sentences" not in SYSTEM_PROMPT.lower()


def test_safety_rejects_leaked_reasoning():
    ok, reason = SafetyProvider().validate_response(LEAKED_THINKING, False)
    assert ok is False
    assert reason == "reasoning"


def test_first_turn_prompt_does_not_imply_earlier_chat():
    provider = OllamaProvider("http://127.0.0.1:11434", "mistral:latest", "mistral:latest")
    messages = provider._build_messages("hello", "", "", [])
    system = messages[0]["content"].lower()
    assert "first message" not in system
    assert "last message" not in system
    assert messages[-1]["content"] == "hello"
    assert len(messages) == 2


def test_later_turn_does_not_claim_this_is_the_first_message():
    provider = OllamaProvider("http://127.0.0.1:11434", "mistral:latest", "mistral:latest")
    messages = provider._build_messages(
        "hello",
        "",
        "",
        [{"role": "user", "text": "I'm sad"}, {"role": "assistant", "text": "What's going on?"}],
    )
    system = messages[0]["content"].lower()
    assert "first message" not in system


def test_rag_context_is_not_labeled_as_notes():
    provider = OllamaProvider("http://127.0.0.1:11434", "mistral:latest", "mistral:latest")
    messages = provider._build_messages("what is anxiety?", "Anxiety is a feeling of worry.", "", [])
    user = messages[-1]["content"].lower()
    assert "notes" not in user
    assert "anxiety is a feeling" in user


def test_counseling_script_is_stripped():
    from app.services.llm.provider import looks_like_lecture, parse_final_response

    raw = (
        "I'm really sorry to hear that you're feeling unsure about what to do next. "
        "It can be tough when we're faced with difficult situations like this one. "
        "One thing that might help is taking some time for yourself. "
        "If you need more support, there are resources available such as Tele-Manas (14416)."
    )
    assert looks_like_lecture(raw) is True
    cleaned = parse_final_response(raw)
    assert "tele-manas" not in cleaned.lower()
    assert "one thing that might help" not in cleaned.lower()
    assert "14416" not in cleaned


def test_first_turn_invented_history_is_stripped():
    from app.services.llm.provider import parse_final_response

    raw = "Oh, you seemed a bit heavy in your last message. What's going on?"
    cleaned = parse_final_response(raw, first_turn=True)
    assert "last message" not in cleaned.lower()
    assert "you seemed" not in cleaned.lower()
