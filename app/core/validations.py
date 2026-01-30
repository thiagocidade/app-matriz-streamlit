from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

@dataclass(frozen=True)
class ValidationResult:
    ok: bool
    missing: list[str]

def require_columns(df, required: Iterable[str]) -> ValidationResult:
    required = list(required)
    missing = [c for c in required if c not in df.columns]
    return ValidationResult(ok=len(missing)==0, missing=missing)
