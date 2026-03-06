# Paradisiaque Integration Map

This document maps imported concepts from upstream repositories into this implementation.

## 1) Hound Integration (`/hound`)

Applied components:

- Autonomous audit workflow entrypoints are bridged through `paradisiaque/hound_bridge.py`.
- Project lifecycle support:
  - `create_project()`
  - `build_graph_auto()`
  - `run_audit()`
- Hypothesis ingestion:
  - Reads Hound `hypotheses.json`
  - Converts hypotheses into Paradisiaque memory records.

Where implemented:

- `paradisiaque/hound_bridge.py`
- `paradisiaque/agent.py` (`ingest_hound_project`, `scan`)

Notes:

- Hound itself still requires its own dependencies and model config to execute.

## 2) SAGE Integration (`/sage`)

Applied concepts from SAGE memory and PoE design:

- Memory lifecycle states:
  - `proposed`, `validated`, `committed`, `challenged`, `deprecated`
- Memory types:
  - `fact`, `observation`, `inference`
- Confidence dynamics:
  - Exponential time decay by domain
  - Corroboration boost via logarithmic factor
- Crucial-memory selection:
  - score uses confidence + severity + corroboration + evidence count.

Where implemented:

- `paradisiaque/types.py`
- `paradisiaque/memory_ledger.py`
- `paradisiaque/agent.py`

## 3) OPH Ethics Integration (`/observer-patch-holography`)

Applied as operational policy constraints (not treated as scientific proof):

- No-harm orientation toward users.
- Anti-extraction and anti-deception posture.
- Transparency and evidence requirements for claims.
- User sovereignty controls (flag centralization and coercive controls).

Where implemented:

- `paradisiaque/ethics.py`
- `paradisiaque/agent.py` (policy assessment on signals/hypotheses)

## 4) Smart-Contract Extraction Detection

Contract-specific heuristic signals:

- Owner drain paths
- Privileged minting
- Dynamic fee/tax control
- Blacklist/freeze control
- Upgrade/admin trust surface
- `tx.origin`, `delegatecall`, `selfdestruct`

Where implemented:

- `paradisiaque/extractive_signals.py`
- `paradisiaque/agent.py`

Semantic exploit classes:

- Honeypot sell lock
- Stealth mint
- Fee trap escalation
- Blacklist exit denial
- Liquidity extraction route
- Proxy upgrade takeover
- Privileged arbitrary call
- Privileged balance rewrite

Where implemented:

- `paradisiaque/semantic_exploits.py`
- `paradisiaque/agent.py`

## 5) Runtime Outputs

- Memory ledger: `./.paradisiaque/memory_ledger.json`
- Reports: `./.paradisiaque/reports/*.md`
- Hound project state: `./.hound/projects/*`

## 6) Live Audit Bootstrap

- Python 3.10+ bootstrap script for live Hound audits:
  - `scripts/bootstrap_hound_python310.sh`
