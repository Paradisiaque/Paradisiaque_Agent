#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV_DIR="${ROOT}/.venv"
HOUND_REQ="${ROOT}/hound/requirements.txt"
HOUND_CONFIG="${ROOT}/hound/config.yaml"
export PATH="${HOME}/.local/bin:${PATH}"

log() {
  printf "[bootstrap] %s\n" "$1" >&2
}

fail() {
  printf "[bootstrap][error] %s\n" "$1" >&2
  exit 1
}

py_is_310_plus() {
  local cmd="$1"
  "$cmd" - <<'PY' >/dev/null 2>&1
import sys
sys.exit(0 if sys.version_info >= (3, 10) else 1)
PY
}

choose_python() {
  if [[ -n "${HOUND_PYTHON:-}" ]] && command -v "${HOUND_PYTHON}" >/dev/null 2>&1; then
    if py_is_310_plus "${HOUND_PYTHON}"; then
      echo "${HOUND_PYTHON}"
      return 0
    fi
  fi

  local c
  for c in python3.12 python3.11 python3.10; do
    if command -v "$c" >/dev/null 2>&1 && py_is_310_plus "$c"; then
      echo "$c"
      return 0
    fi
  done
  return 1
}

install_python_if_missing() {
  if ! command -v uv >/dev/null 2>&1 && command -v curl >/dev/null 2>&1; then
    log "uv not found. Attempting to install uv via official installer."
    if curl -LsSf https://astral.sh/uv/install.sh | sh >&2; then
      export PATH="${HOME}/.local/bin:${PATH}"
      log "uv installed to ${HOME}/.local/bin."
    else
      log "uv auto-install failed; trying other managers."
    fi
  fi

  if command -v uv >/dev/null 2>&1; then
    log "No Python >=3.10 found in PATH. Using uv to install Python 3.11."
    uv python install 3.11 >&2
    local candidate
    candidate="$(uv python find 3.11)"
    [[ -n "${candidate}" ]] || fail "uv installed Python but no interpreter path was resolved."
    echo "${candidate}"
    return 0
  fi

  if command -v pyenv >/dev/null 2>&1; then
    local version="3.11.11"
    log "No Python >=3.10 found in PATH. Using pyenv (${version})."
    pyenv install -s "${version}" >&2
    local candidate
    candidate="$(pyenv root)/versions/${version}/bin/python"
    [[ -x "${candidate}" ]] || fail "pyenv install succeeded but interpreter not found: ${candidate}"
    echo "${candidate}"
    return 0
  fi

  if [[ "$(uname -s)" == "Darwin" ]] && command -v brew >/dev/null 2>&1; then
    log "No Python >=3.10 found in PATH. Installing python@3.11 via Homebrew."
    brew install python@3.11 >&2
    local prefix candidate
    prefix="$(brew --prefix python@3.11)"
    candidate="${prefix}/bin/python3.11"
    [[ -x "${candidate}" ]] || fail "Homebrew python@3.11 installed but interpreter not found: ${candidate}"
    echo "${candidate}"
    return 0
  fi

  fail "Could not locate or install Python >=3.10. Install Python 3.10+ (or uv/pyenv) and re-run."
}

create_or_recreate_venv() {
  local py_cmd="$1"
  if [[ -x "${VENV_DIR}/bin/python" ]]; then
    if py_is_310_plus "${VENV_DIR}/bin/python"; then
      log "Using existing .venv (${VENV_DIR})."
      return 0
    fi
    log "Existing .venv is below Python 3.10; recreating."
    rm -rf "${VENV_DIR}"
  fi
  log "Creating .venv with ${py_cmd}."
  "${py_cmd}" -m venv "${VENV_DIR}"
}

install_hound_deps() {
  if hound_deps_present; then
    log "Hound dependencies already present in .venv; skipping reinstall."
    return 0
  fi

  if [[ ! -f "${HOUND_REQ}" ]]; then
    fail "Hound requirements file missing: ${HOUND_REQ}"
  fi

  local pip_cmd="${VENV_DIR}/bin/pip"
  if "${pip_cmd}" install -r "${HOUND_REQ}"; then
    log "Installed Hound dependencies."
    return 0
  fi

  log "Full requirements failed; retrying without xai-sdk fallback."
  local tmp_req
  tmp_req="$(mktemp)"
  grep -v '^[[:space:]]*xai-sdk' "${HOUND_REQ}" > "${tmp_req}"
  "${pip_cmd}" install -r "${tmp_req}"
  rm -f "${tmp_req}"
  log "Installed Hound dependencies without xai-sdk."
}

hound_deps_present() {
  "${VENV_DIR}/bin/python" - <<'PY' >/dev/null 2>&1
import importlib
mods = ["typer", "pydantic", "openai", "rich", "networkx", "portalocker", "xai_sdk"]
for name in mods:
    importlib.import_module(name)
PY
}

write_env_hint() {
  cat > "${ROOT}/.env.hound" <<EOF
# Source this file before live Hound audits:
#   source .env.hound
export HOUND_PYTHON="${VENV_DIR}/bin/python"
export HOUND_HOME="${ROOT}/.hound"
EOF
}

write_hound_config_if_missing() {
  if [[ -f "${HOUND_CONFIG}" ]]; then
    log "Found existing Hound config: ${HOUND_CONFIG}"
    return 0
  fi

  mkdir -p "${ROOT}/.hound/projects"
  log "Writing openai-first Hound config."
  cat > "${HOUND_CONFIG}" <<'EOF'
openai:
  api_key_env: OPENAI_API_KEY

models:
  graph:
    provider: openai
    model: gpt-5
    max_context: 256000
  scout:
    provider: openai
    model: gpt-5-mini
    max_context: 256000
  strategist:
    provider: openai
    model: gpt-5
    max_context: 256000
  lightweight:
    provider: openai
    model: gpt-4o-mini
  finalize:
    provider: openai
    model: gpt-5
  reporting:
    provider: openai
    model: gpt-4o

context:
  max_tokens: 256000
  compression_threshold: 0.75
EOF
  log "Set OPENAI_API_KEY before running live graph/audit stages."
}

validate_runtime() {
  local py="${VENV_DIR}/bin/python"
  "${py}" - <<'PY'
import importlib
mods = ["typer", "pydantic", "openai", "rich", "networkx", "portalocker"]
for name in mods:
    importlib.import_module(name)
print("runtime-check-ok")
PY
  "${py}" "${ROOT}/hound/hound.py" --help >/dev/null
  log "Validation passed: Hound CLI is runnable with Python >=3.10."
}

main() {
  log "Bootstrapping live Hound audit runtime for Paradisiaque."
  local py_cmd
  if py_cmd="$(choose_python)"; then
    log "Selected Python interpreter: ${py_cmd}"
  else
    py_cmd="$(install_python_if_missing)"
    log "Installed and selected Python interpreter: ${py_cmd}"
  fi

  create_or_recreate_venv "${py_cmd}"

  local py="${VENV_DIR}/bin/python"
  if [[ "${BOOTSTRAP_UPGRADE_TOOLS:-0}" == "1" ]]; then
    log "Upgrading packaging tooling."
    "${py}" -m pip install --upgrade pip setuptools wheel || log "Packaging tooling upgrade skipped (offline)."
  else
    log "Skipping packaging tooling upgrade (set BOOTSTRAP_UPGRADE_TOOLS=1 to enable)."
  fi

  log "Installing Paradisiaque package in editable mode."
  "${VENV_DIR}/bin/pip" install -e "${ROOT}" --no-build-isolation --no-deps

  log "Installing Hound dependencies."
  install_hound_deps

  write_hound_config_if_missing
  write_env_hint
  validate_runtime

  log "Bootstrap complete."
  log "Next: source ${ROOT}/.env.hound && ${VENV_DIR}/bin/python ${ROOT}/hound/hound.py --help"
}

main "$@"
