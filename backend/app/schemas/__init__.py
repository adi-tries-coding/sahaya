from pydantic import BaseModel, EmailStr, Field


class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    preferred_language: str = "en"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: str
    email: str
    preferred_language: str
    long_term_memory_opt_in: bool


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    conversation_id: str | None = None
    language: str | None = None
    language_override: str | None = None


class SourceOut(BaseModel):
    title: str
    source: str
    url: str = ""
    retrieved_at: str | None = None
    trust_level: str = ""
    is_live: bool = False


class ChatResponse(BaseModel):
    response: str
    language: str
    risk_level: str
    confidence: float
    conversation_id: str
    sources: list[SourceOut] = []
    suggested_tools: list[str] = []
    disclaimer: str = "Sahaya is a support and information assistant, not a substitute for professional mental-health care."
    timings: dict | None = None


class TextIn(BaseModel):
    text: str = Field(min_length=1, max_length=8000)


class SpeakIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    language: str | None = "en"
    voice: str | None = None
    risk_level: str | None = "low"


class TranslateIn(BaseModel):
    text: str
    source: str = "auto"
    target: str = "en"


class TransliterateIn(BaseModel):
    text: str
    lang: str = "hi"
    source_script: str = "roman"


class JournalIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=20000)
    mood: int | None = Field(default=None, ge=1, le=10)


class MoodIn(BaseModel):
    mood: int = Field(ge=1, le=10)
    stress: int = Field(ge=1, le=10)
    sleep_hours: float = Field(ge=0, le=24)
    energy: int = Field(ge=1, le=10)
    notes: str = ""


class FeedbackIn(BaseModel):
    message_id: str
    helpful: bool
    reason: str = ""
