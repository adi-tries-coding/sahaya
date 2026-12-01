from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class RiskResult:
    level: str
    confidence: float
    method: str
    matched: list[str] = field(default_factory=list)
    injection: bool = False


class SafetyProvider(Protocol):
    def classify(self, original: str, english: str) -> RiskResult: ...

    def validate_response(self, response: str, retrieved: list[str]) -> tuple[bool, str]: ...
