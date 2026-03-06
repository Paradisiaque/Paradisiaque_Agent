"""Shared data types for the Paradisiaque agent."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4


def utc_now_iso() -> str:
    """Return an ISO8601 UTC timestamp."""
    return datetime.now(timezone.utc).isoformat()


class _StrEnum(str, Enum):
    """Python 3.9 compatible string enum base."""


class MemoryStatus(_StrEnum):
    """Lifecycle status for a memory record."""

    PROPOSED = "proposed"
    VALIDATED = "validated"
    COMMITTED = "committed"
    CHALLENGED = "challenged"
    DEPRECATED = "deprecated"


class MemoryType(_StrEnum):
    """Memory type taxonomy."""

    FACT = "fact"
    OBSERVATION = "observation"
    INFERENCE = "inference"


@dataclass
class MemoryRecord:
    """Ledger record inspired by the SAGE memory model."""

    memory_id: str = field(default_factory=lambda: str(uuid4()))
    submitting_agent: str = "paradisiaque"
    content: str = ""
    memory_type: MemoryType = MemoryType.OBSERVATION
    domain_tag: str = "smart_contract_security"
    confidence_score: float = 0.5
    status: MemoryStatus = MemoryStatus.PROPOSED
    source_refs: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    severity: str = "medium"
    ethics_labels: list[str] = field(default_factory=list)
    evidence_count: int = 0
    corroboration_count: int = 0
    challenge_reason: str = ""
    created_at: str = field(default_factory=utc_now_iso)
    committed_at: str = ""
    deprecated_at: str = ""

    def to_dict(self) -> dict:
        """Serialize to JSON-compatible dict."""
        out = asdict(self)
        out["memory_type"] = self.memory_type.value
        out["status"] = self.status.value
        return out

    @staticmethod
    def from_dict(data: dict) -> "MemoryRecord":
        """Deserialize from dict."""
        return MemoryRecord(
            memory_id=str(data.get("memory_id") or str(uuid4())),
            submitting_agent=str(data.get("submitting_agent") or "paradisiaque"),
            content=str(data.get("content") or ""),
            memory_type=MemoryType(str(data.get("memory_type") or MemoryType.OBSERVATION.value)),
            domain_tag=str(data.get("domain_tag") or "smart_contract_security"),
            confidence_score=float(data.get("confidence_score", 0.5)),
            status=MemoryStatus(str(data.get("status") or MemoryStatus.PROPOSED.value)),
            source_refs=[str(x) for x in (data.get("source_refs") or [])],
            tags=[str(x) for x in (data.get("tags") or [])],
            severity=str(data.get("severity") or "medium"),
            ethics_labels=[str(x) for x in (data.get("ethics_labels") or [])],
            evidence_count=int(data.get("evidence_count") or 0),
            corroboration_count=int(data.get("corroboration_count") or 0),
            challenge_reason=str(data.get("challenge_reason") or ""),
            created_at=str(data.get("created_at") or utc_now_iso()),
            committed_at=str(data.get("committed_at") or ""),
            deprecated_at=str(data.get("deprecated_at") or ""),
        )
