#!/usr/bin/env bash
# Secret scan with gitleaks, with the default rules plus Labra's own (.gitleaks.toml).
# Default: staged changes (pre-commit). --all: whole history.
# Exit 0 clean, 1 secrets found, 2 unchecked (gitleaks missing).
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

if ! command -v gitleaks >/dev/null 2>&1; then
  echo "WARN: gitleaks not installed; secrets unchecked." >&2
  exit 2
fi

if [[ ${1:-} == --all ]]; then
  gitleaks git --config .gitleaks.toml --redact --no-banner . || exit 1
else
  gitleaks git --config .gitleaks.toml --staged --redact --no-banner . || exit 1
fi
