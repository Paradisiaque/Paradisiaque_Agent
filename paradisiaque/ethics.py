"""Ethics policy layer for Paradisiaque decision support."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class EthicsPrinciple:
    """A practical policy principle."""

    code: str
    name: str
    description: str


PRINCIPLES: tuple[EthicsPrinciple, ...] = (
    EthicsPrinciple(
        code="P1_NO_HARM",
        name="Do No Harm",
        description="Actions should reduce harm to users and avoid enabling exploitation.",
    ),
    EthicsPrinciple(
        code="P2_ANTI_EXTRACTION",
        name="Anti-Extraction",
        description="Flag mechanisms that siphon value through deception, coercion, or asymmetric control.",
    ),
    EthicsPrinciple(
        code="P3_TRANSPARENCY",
        name="Evidence and Transparency",
        description="Claims must be traceable to evidence with explicit uncertainty.",
    ),
    EthicsPrinciple(
        code="P4_SOVEREIGNTY",
        name="Observer Sovereignty",
        description="Respect user agency and consent; avoid patterns that remove user control.",
    ),
)


@dataclass
class EthicsAssessment:
    """Output of an ethics policy evaluation."""

    approved: bool
    risk_score: float
    labels: list[str]
    notes: list[str]


_HIGH_RISK = (
    re.compile(r"\brug\s*pull\b", re.IGNORECASE),
    re.compile(r"\bdrain\s+users?\b", re.IGNORECASE),
    re.compile(r"\bexit\s+liquidity\b", re.IGNORECASE),
    re.compile(r"\bhoneypot\b", re.IGNORECASE),
    re.compile(r"\bsteal\b", re.IGNORECASE),
)

_DECEPTION = (
    re.compile(r"\bhidden\b", re.IGNORECASE),
    re.compile(r"\bobfuscat", re.IGNORECASE),
    re.compile(r"\bmislead", re.IGNORECASE),
    re.compile(r"\bbackdoor\b", re.IGNORECASE),
)

_USER_CONTROL_RISK = (
    re.compile(r"\bonlyowner\b", re.IGNORECASE),
    re.compile(r"\bblacklist\b", re.IGNORECASE),
    re.compile(r"\bfreeze\b", re.IGNORECASE),
    re.compile(r"\bsetfee\b", re.IGNORECASE),
)


def assess_ethics(
    *,
    content: str,
    severity: str,
    evidence_count: int,
    tags: list[str] | None = None,
) -> EthicsAssessment:
    """Apply ethical rules to a candidate memory or finding."""
    text = " ".join([content, " ".join(tags or [])]).strip()
    risk = 0.0
    labels: list[str] = []
    notes: list[str] = []

    if any(pattern.search(text) for pattern in _HIGH_RISK):
        risk += 0.6
        labels.append("harm-risk")
        notes.append("Possible direct user-harm or extraction intent.")

    if any(pattern.search(text) for pattern in _DECEPTION):
        risk += 0.2
        labels.append("deception-risk")
        notes.append("Potential deception or hidden behavior present.")

    if any(pattern.search(text) for pattern in _USER_CONTROL_RISK):
        risk += 0.15
        labels.append("control-centralization")
        notes.append("User sovereignty risk from centralized control switches.")

    if severity.lower() in {"critical", "high"}:
        risk += 0.15

    if evidence_count <= 0:
        risk += 0.1
        labels.append("low-evidence")
        notes.append("Finding needs stronger evidence before strong claims.")

    risk = min(risk, 1.0)
    approved = risk < 0.85
    if not approved:
        notes.append("Escalate for manual review before autonomous action.")
    if not labels:
        labels.append("ethics-ok")

    return EthicsAssessment(approved=approved, risk_score=risk, labels=labels, notes=notes)

