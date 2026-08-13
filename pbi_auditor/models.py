"""Modelos de dados compartilhados."""
from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
class ValidationResult:
    rule_id: str
    status: str
    evidence: str
    confidence: float
    source_file: str
    _extra: dict = field(default_factory=dict)