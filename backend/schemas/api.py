from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    language: str = "en"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: str
    email: EmailStr
    language_preference: str
    long_term_memory_opt_in: bool


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: str | None = None
    language_override: str | None = None


class SourceOut(BaseModel):
    title: str
    source: str
    url: str | None = None
    retrieved_at: str | None = None
    trust_level: str | None = None


class ChatResponse(BaseModel):
    response: str
    language: str
    risk_level: str
    confidence: float
    sources: list[SourceOut]
    suggested_tools: list[str]
    disclaimer: str
    conversation_id: str
    message_id: str
    live_data: bool = False


class TextIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class TranslateIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    source: str
    target: str


class TransliterateIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    lang: str
    direction: str = "roman_to_indic"


class JournalIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=20000)
    mood: int | None = Field(default=None, ge=1, le=10)


class JournalOut(BaseModel):
    id: str
    title: str
    body: str
    mood: int | None
    created_at: datetime


class MoodIn(BaseModel):
    mood: int = Field(ge=1, le=10)
    stress: int = Field(ge=1, le=10)
    sleep_hours: float = Field(ge=0, le=24)
    energy: int = Field(ge=1, le=10)
    notes: str = ""


class MoodOut(BaseModel):
    id: str
    mood: int
    stress: int
    sleep_hours: float
    energy: int
    notes: str
    created_at: datetime


class FeedbackIn(BaseModel):
    message_id: str
    helpful: bool
    reason: str | None = None


class HealthOut(BaseModel):
    status: str
    llm: str
    vector_db: str
