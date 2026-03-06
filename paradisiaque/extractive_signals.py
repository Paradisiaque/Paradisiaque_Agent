"""Heuristic extraction-risk scanner for Solidity contracts."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ExtractiveSignal:
    """Detected code pattern that may indicate extractive behavior."""

    rule_id: str
    severity: str
    detail: str
    file_path: str
    line: int
    snippet: str
    source: str = "heuristic"
    exploit_class: str = ""


@dataclass(frozen=True)
class SignalRule:
    """Regex-based detection rule."""

    rule_id: str
    severity: str
    detail: str
    pattern: re.Pattern[str]


RULES: tuple[SignalRule, ...] = (
    SignalRule(
        rule_id="OWNERSHIP_DRAIN",
        severity="critical",
        detail="Owner-controlled withdrawal/drain path detected.",
        pattern=re.compile(r"\bonlyOwner\b.*\b(withdraw|sweep|drain|rescue)\b", re.IGNORECASE),
    ),
    SignalRule(
        rule_id="HIDDEN_MINT",
        severity="high",
        detail="Privileged mint path can inflate supply.",
        pattern=re.compile(r"\bonlyOwner\b.*\bmint\b|\bmint\b.*\bonlyOwner\b", re.IGNORECASE),
    ),
    SignalRule(
        rule_id="DYNAMIC_FEES",
        severity="high",
        detail="Dynamic fee/tax controls may be used to trap users.",
        pattern=re.compile(r"\bset(Buy|Sell|Transfer)?(Tax|Fee)\b|\bmax(Tax|Fee)\b", re.IGNORECASE),
    ),
    SignalRule(
        rule_id="BLACKLIST_CONTROL",
        severity="high",
        detail="Blacklist/freeze controls can block exits or target users.",
        pattern=re.compile(r"\bblacklist\b|\bfreeze\b|\bblocklist\b", re.IGNORECASE),
    ),
    SignalRule(
        rule_id="UPGRADE_ADMIN",
        severity="medium",
        detail="Upgradeable proxy/admin path requires trust assumptions.",
        pattern=re.compile(r"\bupgradeTo\b|\bproxyAdmin\b|\bimplementation\b", re.IGNORECASE),
    ),
    SignalRule(
        rule_id="TX_ORIGIN",
        severity="medium",
        detail="Use of tx.origin can introduce authorization abuse.",
        pattern=re.compile(r"\btx\.origin\b", re.IGNORECASE),
    ),
    SignalRule(
        rule_id="DELEGATECALL",
        severity="high",
        detail="delegatecall usage can create severe execution-context risks.",
        pattern=re.compile(r"\bdelegatecall\s*\(", re.IGNORECASE),
    ),
    SignalRule(
        rule_id="SELFDESTRUCT",
        severity="high",
        detail="Contract can self-destruct, potentially breaking user assumptions.",
        pattern=re.compile(r"\bselfdestruct\s*\(", re.IGNORECASE),
    ),
)


def scan_contract_file(path: Path) -> list[ExtractiveSignal]:
    """Scan a single Solidity file for extractive patterns."""
    signals: list[ExtractiveSignal] = []
    try:
        content = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return signals

    for line_no, line in enumerate(content.splitlines(), start=1):
        normalized = line.strip()
        if not normalized:
            continue
        for rule in RULES:
            if rule.pattern.search(normalized):
                signals.append(
                    ExtractiveSignal(
                        rule_id=rule.rule_id,
                        severity=rule.severity,
                        detail=rule.detail,
                        file_path=str(path),
                        line=line_no,
                        snippet=normalized[:220],
                    )
                )
    return signals


def scan_contract_tree(root: Path) -> list[ExtractiveSignal]:
    """Scan all Solidity files under a directory."""
    all_signals: list[ExtractiveSignal] = []
    root_path = Path(root)
    for file_path in root_path.rglob("*.sol"):
        all_signals.extend(scan_contract_file(file_path))
    return all_signals


def summarize_signals(signals: list[ExtractiveSignal]) -> dict[str, int]:
    """Build counts by severity."""
    summary = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    for signal in signals:
        sev = signal.severity.lower()
        if sev not in summary:
            summary["low"] += 1
        else:
            summary[sev] += 1
    summary["total"] = len(signals)
    return summary
