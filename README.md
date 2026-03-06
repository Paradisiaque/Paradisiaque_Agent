# Paradisiaque

Paradisiaque is a contract-security agent focused on deep reasoning and anti-extraction analysis.

This workspace integrates ideas from:

- `hound`: autonomous graph-based security auditing and long-horizon hypothesis generation.
- `sage`: governed memory lifecycle concepts (proposal/validation/commit/challenge) and confidence dynamics.
- `observer-patch-holography`: ethics inspiration around consistency, non-harm, and transparent accountability.

## What Is Implemented

- A runnable CLI package: `paradisiaque`.
- A Solidity extraction-risk scanner (`regex` heuristics for privileged drains, dynamic taxes, blacklist controls, etc.).
- A semantic exploit-class analyzer for deception/extraction patterns with function-level checks.
- A local memory ledger with SAGE-style lifecycle statuses and confidence decay/corroboration scoring.
- A Hound bridge to:
  - create projects,
  - optionally build graphs,
  - optionally run audit mode,
  - ingest `hypotheses.json` into Paradisiaque memories.
- Ethics policy checks applied to each finding/memory before status escalation.
- Markdown report generation with prioritized "crucial memories."

## Install

```bash
cd "/Users/paradisiaque/Documents/New project/Paradisiaque"
python3 -m pip install -e .
```

## Live Hound Audit Bootstrap (Python 3.10+)

To fully enable live `hound` audits inside Paradisiaque:

```bash
cd "/Users/paradisiaque/Documents/New project/Paradisiaque"
./scripts/bootstrap_hound_python310.sh
export OPENAI_API_KEY="your_key_here"
source .env.hound
```

The bootstrap script provisions a Python 3.10+ runtime (or uses one already installed), creates/repairs `./.venv`, installs Paradisiaque + Hound dependencies, and verifies `hound` is runnable.

## Quick Start

1) Scan Solidity code with heuristic extraction detection:

```bash
paradisiaque scan /path/to/contracts
```

2) Scan + run Hound pipeline:

```bash
paradisiaque scan /path/to/contracts \
  --project myaudit \
  --run-hound \
  --graph-build \
  --hound-audit-mode sweep
```

3) Ingest an existing Hound project:

```bash
paradisiaque ingest-hound myaudit
```

4) View prioritized memory set:

```bash
paradisiaque memories --top 15 --min-confidence 0.6
```

## Files and Outputs

- Config: `paradisiaque.toml` (optional; see `paradisiaque.toml.example`)
- Data root (default): `./.paradisiaque/`
- Memory ledger: `./.paradisiaque/memory_ledger.json`
- Reports: `./.paradisiaque/reports/`
- Local Hound project store (bridge default): `./.hound/projects/`

## Ethical Positioning

Paradisiaque uses OPH-inspired ethics as an operational behavior policy:

- reduce user harm,
- detect and resist extraction patterns,
- preserve user agency,
- keep claims evidence-backed and explicit about uncertainty.

These ethics controls are applied as engineering policy gates for the agent. They are not treated as scientific proof of any cosmological claims.

## Notes

- Hound execution requires its Python dependencies and configured model/API credentials in the vendored `hound` project.
- Hound itself requires Python 3.10+.
- If Hound cannot execute, Paradisiaque still performs local extraction-risk scanning and memory curation.
- Semantic class references: `docs/EXPLOIT_CLASSES.md`.
