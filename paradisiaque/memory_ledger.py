"""Memory ledger with confidence decay and crucial-memory selection."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from paradisiaque.types import MemoryRecord, MemoryStatus, MemoryType, utc_now_iso

DEFAULT_DECAY_RATE = 0.005
DOMAIN_DECAY_RATES = {
    "smart_contract_security": 0.002,
    "crypto": 0.001,
    "vuln_intel": 0.01,
}


def parse_iso(dt: str) -> datetime:
    """Parse ISO timestamp with UTC fallback."""
    if not dt:
        return datetime.now(timezone.utc)
    try:
        value = datetime.fromisoformat(dt)
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value
    except ValueError:
        return datetime.now(timezone.utc)


def get_decay_rate(domain_tag: str) -> float:
    """Return confidence decay rate for a domain."""
    return DOMAIN_DECAY_RATES.get(domain_tag, DEFAULT_DECAY_RATE)


def compute_confidence(
    initial_confidence: float,
    created_at_iso: str,
    now_iso: str,
    corroboration_count: int,
    domain_tag: str,
) -> float:
    """SAGE-inspired confidence function with temporal decay + corroboration lift."""
    created_at = parse_iso(created_at_iso)
    now = parse_iso(now_iso)
    delta_days = max((now - created_at).total_seconds() / 86400.0, 0.0)
    decay = math.exp(-get_decay_rate(domain_tag) * delta_days)
    corroboration_boost = 1.0 + 0.1 * math.log(1.0 + max(corroboration_count, 0))
    value = initial_confidence * decay * corroboration_boost
    return max(0.0, min(1.0, value))


@dataclass
class CrucialMemory:
    """Scored memory entry for prioritization."""

    memory: MemoryRecord
    score: float
    effective_confidence: float


class MemoryLedger:
    """JSON-backed local memory ledger."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._save([])

    def _load(self) -> list[MemoryRecord]:
        try:
            with open(self.path, encoding="utf-8") as handle:
                data = json.load(handle)
            return [MemoryRecord.from_dict(item) for item in data]
        except (json.JSONDecodeError, OSError, TypeError, ValueError):
            return []

    def _save(self, records: list[MemoryRecord]) -> None:
        payload = [record.to_dict() for record in records]
        with open(self.path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)

    def list(self) -> list[MemoryRecord]:
        """Return all memories."""
        return self._load()

    def upsert(self, record: MemoryRecord) -> None:
        """Insert or replace a memory by ID."""
        records = self._load()
        by_id = {item.memory_id: item for item in records}
        by_id[record.memory_id] = record
        self._save(list(by_id.values()))

    def propose(
        self,
        *,
        content: str,
        memory_type: MemoryType,
        domain_tag: str,
        confidence: float,
        source_refs: list[str] | None = None,
        tags: list[str] | None = None,
        severity: str = "medium",
        ethics_labels: list[str] | None = None,
        evidence_count: int = 0,
        submitting_agent: str = "paradisiaque",
    ) -> MemoryRecord:
        """Create a new proposed memory."""
        record = MemoryRecord(
            content=content.strip(),
            memory_type=memory_type,
            domain_tag=domain_tag.strip() or "smart_contract_security",
            confidence_score=max(0.0, min(1.0, confidence)),
            status=MemoryStatus.PROPOSED,
            source_refs=[str(x) for x in (source_refs or [])],
            tags=[str(x) for x in (tags or [])],
            severity=severity.strip() or "medium",
            ethics_labels=[str(x) for x in (ethics_labels or [])],
            evidence_count=max(0, evidence_count),
            submitting_agent=submitting_agent,
        )
        self.upsert(record)
        return record

    def set_status(self, memory_id: str, status: MemoryStatus, reason: str = "") -> bool:
        """Set memory lifecycle status."""
        records = self._load()
        updated = False
        for record in records:
            if record.memory_id != memory_id:
                continue
            record.status = status
            if status == MemoryStatus.COMMITTED:
                record.committed_at = utc_now_iso()
            if status == MemoryStatus.DEPRECATED:
                record.deprecated_at = utc_now_iso()
            if status == MemoryStatus.CHALLENGED and reason:
                record.challenge_reason = reason
            updated = True
            break
        if updated:
            self._save(records)
        return updated

    def corroborate(self, memory_id: str, count: int = 1) -> bool:
        """Increase corroboration count on a memory."""
        records = self._load()
        updated = False
        for record in records:
            if record.memory_id == memory_id:
                record.corroboration_count += max(count, 0)
                updated = True
                break
        if updated:
            self._save(records)
        return updated

    def challenge(self, memory_id: str, reason: str) -> bool:
        """Mark a memory as challenged and reduce confidence."""
        records = self._load()
        updated = False
        for record in records:
            if record.memory_id == memory_id:
                record.status = MemoryStatus.CHALLENGED
                record.challenge_reason = reason.strip()
                record.confidence_score = max(0.0, record.confidence_score - 0.2)
                updated = True
                break
        if updated:
            self._save(records)
        return updated

    def select_crucial(
        self,
        *,
        limit: int = 10,
        min_confidence: float = 0.5,
        include_statuses: tuple[MemoryStatus, ...] = (
            MemoryStatus.PROPOSED,
            MemoryStatus.VALIDATED,
            MemoryStatus.COMMITTED,
        ),
    ) -> list[CrucialMemory]:
        """Select high-value memories for strategic context."""
        now_iso = utc_now_iso()
        allowed = {status.value for status in include_statuses}
        records = self._load()
        scored: list[CrucialMemory] = []
        for record in records:
            if record.status.value not in allowed:
                continue
            effective_conf = compute_confidence(
                initial_confidence=record.confidence_score,
                created_at_iso=record.created_at,
                now_iso=now_iso,
                corroboration_count=record.corroboration_count,
                domain_tag=record.domain_tag,
            )
            if effective_conf < min_confidence:
                continue
            severity_weight = {
                "critical": 0.3,
                "high": 0.2,
                "medium": 0.1,
                "low": 0.0,
            }.get(record.severity.lower(), 0.05)
            score = (
                effective_conf
                + 0.05 * record.corroboration_count
                + 0.02 * record.evidence_count
                + severity_weight
            )
            scored.append(
                CrucialMemory(memory=record, score=score, effective_confidence=effective_conf)
            )

        scored.sort(key=lambda item: item.score, reverse=True)
        return scored[: max(limit, 0)]

