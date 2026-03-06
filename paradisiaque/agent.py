"""Paradisiaque orchestration layer."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from paradisiaque.config import ParadisiaqueConfig
from paradisiaque.ethics import assess_ethics
from paradisiaque.extractive_signals import (
    ExtractiveSignal,
    scan_contract_tree,
    summarize_signals,
)
from paradisiaque.hound_bridge import (
    CommandResult,
    build_graph_auto,
    create_project,
    hound_available,
    load_hypotheses,
    run_audit,
)
from paradisiaque.memory_ledger import CrucialMemory, MemoryLedger
from paradisiaque.semantic_exploits import semantic_scan_contract_tree
from paradisiaque.types import MemoryStatus, MemoryType


def severity_confidence(severity: str) -> float:
    """Map severity to baseline confidence."""
    return {
        "critical": 0.92,
        "high": 0.82,
        "medium": 0.68,
        "low": 0.52,
    }.get(severity.lower(), 0.6)


@dataclass
class ScanOutcome:
    """Result of a Paradisiaque scan run."""

    target: str
    signal_count: int
    memory_count: int
    crucial_count: int
    report_path: str
    hound_steps: list[str]
    semantic_count: int


class ParadisiaqueAgent:
    """Main agent driver."""

    def __init__(self, config: ParadisiaqueConfig):
        self.config = config
        self.ledger = MemoryLedger(config.ledger_path)

    def _signal_to_memory(self, signal: ExtractiveSignal) -> None:
        content = (
            f"Potential extractive risk [{signal.rule_id}] at "
            f"{signal.file_path}:{signal.line}. {signal.detail}"
        )
        evidence_weight = 2 if signal.source == "semantic" else 1
        assessment = assess_ethics(
            content=content,
            severity=signal.severity,
            evidence_count=evidence_weight,
            tags=[signal.rule_id, signal.source],
        )
        confidence = severity_confidence(signal.severity)
        if signal.source == "semantic":
            confidence = min(0.98, confidence + 0.08)
        tags = ["extractive-pattern", signal.rule_id, "solidity", f"source:{signal.source}"]
        if signal.exploit_class:
            tags.append(f"class:{signal.exploit_class}")
        record = self.ledger.propose(
            content=content,
            memory_type=MemoryType.OBSERVATION,
            domain_tag="smart_contract_security",
            confidence=confidence,
            source_refs=[f"{signal.file_path}:{signal.line}"],
            tags=tags,
            severity=signal.severity,
            ethics_labels=assessment.labels,
            evidence_count=evidence_weight,
            submitting_agent="paradisiaque-signal-scanner",
        )
        if assessment.approved:
            self.ledger.set_status(record.memory_id, MemoryStatus.VALIDATED)
        else:
            self.ledger.challenge(record.memory_id, "; ".join(assessment.notes))

    def ingest_hound_project(self, project_name: str) -> int:
        """Ingest Hound hypotheses into the memory ledger."""
        hypotheses = load_hypotheses(project_name)
        ingested = 0
        for hyp in hypotheses:
            title = str(hyp.get("title") or "Untitled hypothesis")
            description = str(hyp.get("description") or "").strip()
            vuln_type = str(hyp.get("vulnerability_type") or "unknown")
            severity = str(hyp.get("severity") or "medium")
            content = f"{title}: {description}"
            evidence = hyp.get("evidence") or []
            evidence_count = len(evidence) if isinstance(evidence, list) else 0
            confidence = hyp.get("confidence", severity_confidence(severity))
            try:
                confidence = float(confidence)
            except (TypeError, ValueError):
                confidence = severity_confidence(severity)
            refs = [str(x) for x in (hyp.get("node_refs") or [])]

            assessment = assess_ethics(
                content=content,
                severity=severity,
                evidence_count=evidence_count,
                tags=[vuln_type, "hound-hypothesis"],
            )
            record = self.ledger.propose(
                content=content,
                memory_type=MemoryType.INFERENCE,
                domain_tag="smart_contract_security",
                confidence=confidence,
                source_refs=refs,
                tags=["hound-hypothesis", f"vulnerability:{vuln_type}"],
                severity=severity,
                ethics_labels=assessment.labels,
                evidence_count=evidence_count,
                submitting_agent="paradisiaque-hound-bridge",
            )
            status = str(hyp.get("status") or "").lower()
            if status in {"confirmed", "supported"}:
                self.ledger.set_status(record.memory_id, MemoryStatus.COMMITTED)
            elif status in {"rejected", "refuted"}:
                self.ledger.set_status(record.memory_id, MemoryStatus.DEPRECATED)
            else:
                self.ledger.set_status(record.memory_id, MemoryStatus.VALIDATED)
            ingested += 1
        return ingested

    def _write_report(
        self,
        *,
        target: Path,
        signals: list[ExtractiveSignal],
        crucial: list[CrucialMemory],
        hound_steps: list[str],
    ) -> Path:
        """Write a markdown report."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_path = self.config.reports_dir / f"scan_{target.name}_{timestamp}.md"
        signal_summary = summarize_signals(signals)
        heuristic_signals = [sig for sig in signals if sig.source == "heuristic"]
        semantic_signals = [sig for sig in signals if sig.source == "semantic"]

        lines: list[str] = []
        lines.append(f"# Paradisiaque Scan Report - {target}")
        lines.append("")
        lines.append("## Summary")
        lines.append(f"- Total signals: {signal_summary.get('total', 0)}")
        lines.append(f"- Regex heuristic signals: {len(heuristic_signals)}")
        lines.append(f"- Semantic exploit-class findings: {len(semantic_signals)}")
        lines.append(f"- Critical: {signal_summary.get('critical', 0)}")
        lines.append(f"- High: {signal_summary.get('high', 0)}")
        lines.append(f"- Medium: {signal_summary.get('medium', 0)}")
        lines.append("")
        lines.append("## Hound Integration")
        if hound_steps:
            for item in hound_steps:
                lines.append(f"- {item}")
        else:
            lines.append("- Hound was not executed in this run.")
        lines.append("")
        lines.append("## Top Crucial Memories")
        if crucial:
            for idx, item in enumerate(crucial, start=1):
                mem = item.memory
                lines.append(
                    f"{idx}. [{mem.severity.upper()}] {mem.content} "
                    f"(score={item.score:.3f}, confidence={item.effective_confidence:.3f})"
                )
                if mem.source_refs:
                    lines.append(f"   - refs: {', '.join(mem.source_refs[:3])}")
                if mem.ethics_labels:
                    lines.append(f"   - ethics: {', '.join(mem.ethics_labels)}")
        else:
            lines.append("No crucial memories passed the selection threshold.")
        lines.append("")
        lines.append("## Semantic Exploit Classes")
        if semantic_signals:
            for signal in semantic_signals[:60]:
                cls = signal.exploit_class or "UnknownClass"
                lines.append(
                    f"- [{signal.severity.upper()}] {cls} "
                    f"{signal.file_path}:{signal.line} - {signal.detail}"
                )
        else:
            lines.append("- No semantic exploit-class findings detected.")
        lines.append("")
        lines.append("## High-Risk Code Signals")
        high = [s for s in signals if s.severity in {"critical", "high"}]
        if high:
            for signal in high[:50]:
                lines.append(
                    f"- [{signal.severity.upper()}] {signal.rule_id} {signal.file_path}:{signal.line} "
                    f"- {signal.detail}"
                )
        else:
            lines.append("- No high-risk heuristic signals detected.")
        lines.append("")
        lines.append("## Ethics Policy Note")
        lines.append(
            "Paradisiaque applies an overlap-consistency inspired policy: prioritize user safety, "
            "anti-extraction behavior, and evidence-backed claims."
        )
        lines.append(
            "This policy layer is operational guidance for agent behavior, not a proof of any "
            "underlying cosmological theory."
        )
        lines.append("")

        report_path.write_text("\n".join(lines), encoding="utf-8")
        return report_path

    def scan(
        self,
        *,
        target: Path,
        project_name: str | None = None,
        run_hound_pipeline: bool = False,
        run_graph_build: bool = False,
        run_hound_audit_mode: str | None = None,
        hound_files: list[str] | None = None,
    ) -> ScanOutcome:
        """Run extraction scan + memory curation; optionally run Hound steps."""
        target = Path(target).resolve()
        if not target.exists():
            raise FileNotFoundError(f"Target path does not exist: {target}")

        hound_steps: list[str] = []
        if run_hound_pipeline and hound_available() and project_name:
            create_result = create_project(project_name, target)
            if create_result.ok:
                hound_steps.append(f"Created Hound project '{project_name}'.")
            else:
                hound_steps.append(
                    f"Project create returned {create_result.returncode}: "
                    f"{(create_result.stderr or create_result.stdout).strip()[:300]}"
                )

            if run_graph_build:
                graph_result = build_graph_auto(project_name, files=hound_files)
                hound_steps.append(self._format_result("Graph build", graph_result))

            if run_hound_audit_mode:
                audit_result = run_audit(project_name, mode=run_hound_audit_mode)
                hound_steps.append(self._format_result("Audit", audit_result))

            ingested = self.ingest_hound_project(project_name)
            hound_steps.append(f"Ingested {ingested} Hound hypotheses into memory ledger.")
        elif run_hound_pipeline and not project_name:
            hound_steps.append("Skipped Hound pipeline because no project name was supplied.")
        elif run_hound_pipeline and not hound_available():
            hound_steps.append("Skipped Hound pipeline because local hound/hound.py was not found.")

        heuristic_signals = scan_contract_tree(target)
        semantic_signals = semantic_scan_contract_tree(target)
        signals = self._dedupe_signals(heuristic_signals + semantic_signals)
        for signal in signals:
            self._signal_to_memory(signal)

        crucial = self.ledger.select_crucial(
            limit=12,
            min_confidence=self.config.min_crucial_confidence,
        )
        report_path = self._write_report(
            target=target,
            signals=signals,
            crucial=crucial,
            hound_steps=hound_steps,
        )
        return ScanOutcome(
            target=str(target),
            signal_count=len(signals),
            memory_count=len(self.ledger.list()),
            crucial_count=len(crucial),
            report_path=str(report_path),
            hound_steps=hound_steps,
            semantic_count=len(semantic_signals),
        )

    @staticmethod
    def _format_result(label: str, result: CommandResult) -> str:
        """Format command result to short log line."""
        if result.ok:
            return f"{label}: OK"
        detail = (result.stderr or result.stdout or "").strip()
        if len(detail) > 240:
            tail = ""
            for line in reversed(detail.splitlines()):
                if line.strip():
                    tail = line.strip()
                    break
            if tail and len(tail) <= 200:
                detail = f"... {tail}"
            else:
                detail = detail[:237] + "..."
        return f"{label}: failed ({result.returncode}) - {detail}"

    @staticmethod
    def _dedupe_signals(signals: list[ExtractiveSignal]) -> list[ExtractiveSignal]:
        """Deduplicate by rule/file/line while preferring semantic findings."""
        by_key: dict[tuple[str, str, int], ExtractiveSignal] = {}
        for signal in signals:
            key = (signal.rule_id, signal.file_path, signal.line)
            existing = by_key.get(key)
            if existing is None:
                by_key[key] = signal
                continue
            if existing.source != "semantic" and signal.source == "semantic":
                by_key[key] = signal
        return list(by_key.values())
