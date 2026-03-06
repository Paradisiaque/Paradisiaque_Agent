"""CLI entrypoint for Paradisiaque."""

from __future__ import annotations

import argparse
from pathlib import Path

from paradisiaque.agent import ParadisiaqueAgent
from paradisiaque.config import load_config
from paradisiaque.memory_ledger import MemoryLedger


def build_parser() -> argparse.ArgumentParser:
    """Create CLI parser."""
    parser = argparse.ArgumentParser(
        prog="paradisiaque",
        description="Paradisiaque: deep smart-contract reasoning and anti-extraction agent.",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Path to paradisiaque.toml",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    scan_cmd = sub.add_parser("scan", help="Scan a contract codebase and build memory report.")
    scan_cmd.add_argument("target", type=Path, help="Path to contract repo/directory.")
    scan_cmd.add_argument("--project", type=str, default=None, help="Hound project name.")
    scan_cmd.add_argument(
        "--run-hound",
        action="store_true",
        help="Run Hound project pipeline before ingesting hypotheses.",
    )
    scan_cmd.add_argument(
        "--graph-build",
        action="store_true",
        help="Run `hound graph build --auto` during Hound pipeline.",
    )
    scan_cmd.add_argument(
        "--hound-audit-mode",
        choices=["sweep", "intuition"],
        default=None,
        help="Optional `hound agent audit --mode` run.",
    )
    scan_cmd.add_argument(
        "--hound-file",
        action="append",
        default=[],
        help="Repeated file whitelist entry for Hound graph build.",
    )

    ingest_cmd = sub.add_parser("ingest-hound", help="Ingest existing Hound hypotheses into ledger.")
    ingest_cmd.add_argument("project", type=str, help="Hound project name.")

    mem_cmd = sub.add_parser("memories", help="Show prioritized crucial memories.")
    mem_cmd.add_argument("--top", type=int, default=10, help="Number of memories to display.")
    mem_cmd.add_argument(
        "--min-confidence",
        type=float,
        default=0.6,
        help="Minimum effective confidence threshold.",
    )
    return parser


def _cmd_scan(args: argparse.Namespace, root: Path) -> int:
    cfg = load_config(root=root, config_path=args.config)
    agent = ParadisiaqueAgent(cfg)
    outcome = agent.scan(
        target=args.target,
        project_name=args.project,
        run_hound_pipeline=bool(args.run_hound),
        run_graph_build=bool(args.graph_build),
        run_hound_audit_mode=args.hound_audit_mode,
        hound_files=list(args.hound_file or []),
    )
    print(f"Target: {outcome.target}")
    print(f"Signals: {outcome.signal_count}")
    print(f"Semantic exploit findings: {outcome.semantic_count}")
    print(f"Memories (ledger total): {outcome.memory_count}")
    print(f"Crucial memories selected: {outcome.crucial_count}")
    print(f"Report: {outcome.report_path}")
    if outcome.hound_steps:
        print("Hound steps:")
        for step in outcome.hound_steps:
            print(f"- {step}")
    return 0


def _cmd_ingest_hound(args: argparse.Namespace, root: Path) -> int:
    cfg = load_config(root=root, config_path=args.config)
    agent = ParadisiaqueAgent(cfg)
    count = agent.ingest_hound_project(args.project)
    print(f"Ingested {count} hypotheses from Hound project '{args.project}'.")
    return 0


def _cmd_memories(args: argparse.Namespace, root: Path) -> int:
    cfg = load_config(root=root, config_path=args.config)
    ledger = MemoryLedger(cfg.ledger_path)
    crucial = ledger.select_crucial(
        limit=max(args.top, 0),
        min_confidence=max(0.0, min(float(args.min_confidence), 1.0)),
    )
    if not crucial:
        print("No memories met the threshold.")
        return 0
    for idx, item in enumerate(crucial, start=1):
        mem = item.memory
        print(
            f"{idx}. [{mem.severity.upper()}] {mem.content} "
            f"(score={item.score:.3f}, conf={item.effective_confidence:.3f}, status={mem.status.value})"
        )
    return 0


def main() -> int:
    """CLI main."""
    parser = build_parser()
    args = parser.parse_args()
    root = Path.cwd()
    if args.command == "scan":
        return _cmd_scan(args, root)
    if args.command == "ingest-hound":
        return _cmd_ingest_hound(args, root)
    if args.command == "memories":
        return _cmd_memories(args, root)
    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
