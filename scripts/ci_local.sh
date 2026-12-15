#!/usr/bin/env bash
# Local gate. CI runs this same script, so green here means green there.
#
#   scripts/ci_local.sh                 all stages
#   scripts/ci_local.sh --only lint     one stage (repeatable)
#   scripts/ci_local.sh --only stack    build the image and smoke-test the stack (only on request)
#   scripts/ci_local.sh --skip tests    every stage but one (repeatable; CI's fast lane)
#   scripts/ci_local.sh --fast          skip docs and audit
#   scripts/ci_local.sh --dry-run       list stages, run nothing
#   scripts/ci_local.sh --quiet         print only the summary and failures
#   scripts/ci_local.sh --strict        count a WARN as a FAIL (GitHub CI runs this)
#
# Each stage ends PASS, FAIL, WARN or SKIP. WARN means "could not be checked"
# (a tool or Docker is missing) and is never counted as a pass. Exit 1 on any FAIL.
# types, manual, docs and audit run alongside the tests (LABRA_CI_SIDE=off: one after another).
# LABRA_TEST_SHARD=K/N runs the K-th of N shares of the tests (GitHub runs three); coverage
# floors are then checked once the shards are combined, not per shard.
#
# Every run keeps its logs in ${LABRA_CI_LOGS:-.ci/runs}/<UTC time>/: one <stage>.log per
# stage, the test output (pytest.txt), JUnit XML reports (junit.xml; junit-serial.xml for the
# tests marked serial), coverage.json,
# summary.txt, and the failed and flaky tests (failed-tests.txt, flaky.txt, and the end of each
# flaky test's first failure in flaky-detail.txt). The newest 10 runs are kept, and the newest
# failed run is never removed. Each tests stage also appends to history.tsv there, which
# scripts/flaky_report.py reads.
# Every run appends each stage's time to a ledger outside the repo
# (LABRA_CI_LEDGER, by default ~/.local/state/labra/ci-ledger.tsv; "off" turns it off), which
# scripts/ci_ledger.py shows week by week.
# Another CI system points LABRA_CI_LOGS at its artifact directory and collects it.
# The stage_* functions are called by name ("stage_$s"), which shellcheck can't see.
# shellcheck disable=SC2329
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

STAGES=(preflight hygiene lint types imports services tests tracker manual docs audit stack)
only=() skips=() fast=0 dry=0 quiet=0 strict=0
while (($#)); do
  case "$1" in
    --only) only+=("$2"); shift 2 ;;
    --skip) skips+=("$2"); shift 2 ;;
    --fast) fast=1; shift ;;
    --dry-run) dry=1; shift ;;
    --quiet) quiet=1; shift ;;
    --strict) strict=1; shift ;;
    -h|--help) sed -n '2,29p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

for s in ${only[@]+"${only[@]}"} ${skips[@]+"${skips[@]}"}; do
  [[ " ${STAGES[*]} " == *" $s "* ]] || { echo "unknown stage: $s (${STAGES[*]})" >&2; exit 2; }
done

LOGS_ROOT=${LABRA_CI_LOGS:-.ci/runs}
KEEP_RUNS=10
declare -A RESULT SECONDS_TAKEN

# A new directory per run, named by its UTC start time; a suffix keeps same-second runs apart.
new_run_dir() {
  local base n=1 dir
  base="$LOGS_ROOT/$(date -u +%Y%m%dT%H%M%SZ)"
  dir=$base
  mkdir -p "$LOGS_ROOT" || return 1
  until mkdir "$dir" 2>/dev/null; do n=$((n + 1)); dir="$base-$n"; done
  echo "$dir"
}

# Keep the newest $KEEP_RUNS run directories and the newest failed one (marked by a `failed`
# file). Anything else in $LOGS_ROOT is left alone.
prune_runs() {
  local runs=() keep_failed="" d i
  local stamp='[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]T[0-9][0-9][0-9][0-9][0-9][0-9]Z'
  # $stamp is left unquoted on purpose: it is the glob.
  # shellcheck disable=SC2231
  for d in "$LOGS_ROOT"/$stamp "$LOGS_ROOT"/$stamp-*; do
    [[ -d $d ]] && runs+=("${d##*/}")
  done
  # Newest first: by start time, then by the same-second suffix as a number (-10 after -9).
  mapfile -t runs < <(printf '%s\n' "${runs[@]}" | LC_ALL=C sort -t- -k1,1r -k2,2nr)
  for i in "${runs[@]}"; do
    [[ -e $LOGS_ROOT/$i/failed ]] && { keep_failed=$i; break; }
  done
  for ((i = KEEP_RUNS; i < ${#runs[@]}; i++)); do
    [[ ${runs[i]} == "$keep_failed" ]] || rm -rf -- "${LOGS_ROOT:?}/${runs[i]}"
  done
}

wanted() {
  local s=$1
  for o in ${skips[@]+"${skips[@]}"}; do [[ $o == "$s" ]] && return 1; done
  if ((${#only[@]})); then
    for o in "${only[@]}"; do [[ $o == "$s" ]] && return 0; done
    return 1
  fi
  [[ $s == stack ]] && return 1
  ((fast)) && [[ $s == docs || $s == audit ]] && return 1
  return 0
}

# A stage function prints its own output and returns 0 PASS, 1 FAIL, 2 WARN.
stage_preflight() {
  uv lock --check || return 1
  scripts/check_tools.sh
}
stage_hygiene() {
  local worst=0 rc
  for check in scripts/check_footprint.sh scripts/check_changelog_dates.sh \
               scripts/check_version_gate.sh scripts/check_banned_terms.sh \
               scripts/check_shell.sh; do
    echo "-- $check"
    $check; rc=$?
    ((rc == 1)) && worst=1
    ((rc == 2 && worst == 0)) && worst=2
  done
  return "$worst"
}
# Third-party tools may exit 2 on errors, so their failures are mapped to 1 explicitly.
stage_lint() {
  uv run ruff check . && uv run ruff format --check . || return 1
}
stage_types() {
  uv run pyright || return 1
}
stage_imports() {
  uv run lint-imports || return 1
}
stage_services() {
  uv run python scripts/check_services.py --check
}
stage_tests() {
  local out="$RUN_DIR/pytest.txt"
  # Coverage floors are checked by check_coverage.py, so a skipped database run can
  # report them as unchecked instead of failed. A failed test is re-run once: if it then
  # passes it is flaky, and the stage still fails, naming it. The tests run on one worker per
  # CPU, at most 8 (LABRA_TEST_WORKERS=0 runs them one at a time); a file's tests stay together.
  # Tests marked serial hold a time budget, so they run afterwards on an idle machine.
  local pytest=(uv run pytest -q -rfEsR --reruns 1 --cov --cov-fail-under=0)
  export LABRA_RERUN_DETAIL=$RUN_DIR/rerun-detail.txt
  "${pytest[@]}" -m "not serial" --junitxml="$RUN_DIR/junit.xml" \
    -n "${LABRA_TEST_WORKERS:-auto}" --maxprocesses 8 --dist loadfile \
    --cov-report= | tee "$out"
  local rc=${PIPESTATUS[0]} named commit
  side_wait
  "${pytest[@]}" -m serial --junitxml="$RUN_DIR/junit-serial.xml" --cov-append \
    --cov-report=term --cov-report=json:"$RUN_DIR/coverage.json" | tee -a "$out"
  # A shard may hold no serial test at all: pytest then exits 5, "no tests ran".
  local serial=${PIPESTATUS[0]}
  ((serial != 0)) && ! [[ $serial == 5 && -n ${LABRA_TEST_SHARD:-} ]] && rc=1
  commit=$(git rev-parse --short HEAD 2>/dev/null || echo unknown)
  [[ -n $(git status --porcelain 2>/dev/null) ]] && commit+=-dirty
  uv run python scripts/pytest_summary.py "$out" "$RUN_DIR" --history "$LOGS_ROOT/history.tsv" \
    --run "${RUN_DIR##*/}" --commit "$commit" | tee "$RUN_DIR/failed-tests.txt"
  named=${PIPESTATUS[0]}
  ((rc != 0 || named != 0)) && return 1
  if grep -q "SKIPPED.*no Postgres for tests" "$out"; then
    uv run python scripts/check_coverage.py "$RUN_DIR/coverage.json"
    echo "WARN: database tests were skipped (no container runtime and no LABRA_TEST_DATABASE_URL);" \
      "they and coverage are unchecked."
    return 2
  fi
  if [[ -n ${LABRA_TEST_SHARD:-} ]]; then
    echo "Shard $LABRA_TEST_SHARD: coverage is checked once the shards are combined."
  else
    uv run python scripts/check_coverage.py "$RUN_DIR/coverage.json" || return 1
  fi
  if grep -q "SKIPPED.*no browser for e2e tests" "$out"; then
    echo "WARN: the browser test was skipped (no Chromium; run: uv run playwright install chromium);" \
      "keyboard shortcuts and the loading state are unchecked."
    return 2
  fi
}
stage_tracker() {
  uv run python scripts/check_tracker.py
}
stage_manual() {
  uv run python scripts/check_manual.py || return 1
  # Each picture and sample PDF a page names has its generator row and its file.
  uv run python scripts/gen_manual_screenshots.py --check
}
stage_docs() {
  uv run python scripts/check_docs_linked.py || return 1
  uv run zensical build --clean --strict
}
stage_audit() {
  local worst=0 rc
  for check in "uv run python scripts/audit_deps.py --check" \
               scripts/audit_python.sh scripts/osv_scan.sh "scripts/check_secrets.sh --all"; do
    echo "-- $check"
    $check; rc=$?
    ((rc == 1)) && worst=1
    ((rc == 2 && worst == 0)) && worst=2
  done
  return "$worst"
}
stage_stack() {
  local rt rc
  for rt in docker podman; do
    "$rt" info >/dev/null 2>&1 || continue
    for flags in "" --backup; do
      scripts/build_image.sh --builder "$rt" ${flags:+"$flags"}; rc=$?
      ((rc == 0)) || return $((rc == 2 ? 2 : 1))
    done
    scripts/check_image.sh localhost/labra-backup:dev --runtime "$rt" --backup || return 1
    scripts/stack_smoke.sh --compose "$rt compose"
    return
  done
  echo "Neither docker nor podman is reachable; the stack is unchecked."
  return 2
}

if ((!dry)); then
  RUN_DIR=$(new_run_dir) || { echo "cannot create a run directory under $LOGS_ROOT" >&2; exit 2; }
fi

# Stages that need nothing from the others run in the background alongside the tests, each to
# its own log; their results still print in the usual order. The tests stage waits for them
# before its serial run, which holds time budgets and reads the docs build.
# LABRA_CI_SIDE=off runs them one after another.
SIDE=(types manual docs audit)
declare -A SIDE_JOB
side_start() {
  local s
  for s in "${SIDE[@]}"; do
    wanted "$s" || continue
    SIDE_JOB[$s]=1
    (
      t0=$(date +%s)
      "stage_$s" >"$RUN_DIR/$s.log" 2>&1
      echo "$? $(($(date +%s) - t0))" >"$RUN_DIR/.$s.tmp" && mv "$RUN_DIR/.$s.tmp" "$RUN_DIR/.$s.done"
    ) &
  done
}
# Works from a subshell too (the tests stage runs in one when its output goes through tee).
side_wait() {
  local s
  for s in "${!SIDE_JOB[@]}"; do
    until [[ -e $RUN_DIR/.$s.done ]]; do sleep 1; done
  done
}
if ((!dry)) && wanted tests && [[ ${LABRA_CI_SIDE:-on} != off ]]; then side_start; fi

# A stage's result from its exit code: 0 PASS, 2 WARN (FAIL under --strict), else FAIL.
record() {
  local s=$1 rc=$2
  if ((rc == 2 && strict)); then
    echo "WARN counted as FAIL (--strict)" >>"$RUN_DIR/$s.log"
    ((quiet)) || echo "WARN counted as FAIL (--strict)"
    rc=1
  fi
  case $rc in
    0) RESULT[$s]=PASS ;;
    2) RESULT[$s]=WARN ;;
    *) RESULT[$s]=FAIL; ((quiet)) && cat "$RUN_DIR/$s.log" ;;
  esac
}

for s in "${STAGES[@]}"; do
  if ! wanted "$s"; then RESULT[$s]=SKIP; continue; fi
  if ((dry)); then echo "would run: $s"; RESULT[$s]=SKIP; continue; fi
  [[ -n ${SIDE_JOB[$s]:-} ]] && continue
  ((quiet)) || printf '\n\033[1m== %s\033[0m\n' "$s"
  start=$(date +%s)
  if ((quiet)); then
    "stage_$s" >"$RUN_DIR/$s.log" 2>&1; rc=$?
  else
    "stage_$s" 2>&1 | tee "$RUN_DIR/$s.log"; rc=${PIPESTATUS[0]}
  fi
  SECONDS_TAKEN[$s]=$(($(date +%s) - start))
  record "$s" "$rc"
done

# The side stages' results, in stage order, once they have finished.
side_wait
for s in "${STAGES[@]}"; do
  [[ -n ${SIDE_JOB[$s]:-} ]] || continue
  read -r rc took <"$RUN_DIR/.$s.done"
  rm -f "$RUN_DIR/.$s.done"
  if ((!quiet)); then
    printf '\n\033[1m== %s\033[0m (ran alongside the tests)\n' "$s"
    cat "$RUN_DIR/$s.log"
  fi
  SECONDS_TAKEN[$s]=$took
  record "$s" "$rc"
done

pass=0 fail=0 warn=0 skip=0
for s in "${STAGES[@]}"; do
  case ${RESULT[$s]} in PASS) ((pass++)) ;; FAIL) ((fail++)) ;; WARN) ((warn++)) ;; SKIP) ((skip++)) ;; esac
done

summary() {
  printf '%-10s %-6s %s\n' STAGE RESULT TIME
  for s in "${STAGES[@]}"; do
    t=${SECONDS_TAKEN[$s]:-}
    printf '%-10s %-6s %s\n' "$s" "${RESULT[$s]}" "${t:+${t}s}"
  done
  printf '\n%d passed, %d failed, %d unchecked (WARN), %d skipped\n' "$pass" "$fail" "$warn" "$skip"
  if [[ ${RESULT[tests]} == FAIL ]]; then
    echo
    if [[ -s $RUN_DIR/failed-tests.txt ]]; then cat "$RUN_DIR/failed-tests.txt"
    else echo "No test named as failed; see tests.log."; fi
  fi
}

# One row per stage run: time, run, commit, mode, stage, result, seconds.
ledger() {
  local file=${LABRA_CI_LEDGER:-${XDG_STATE_HOME:-$HOME/.local/state}/labra/ci-ledger.tsv}
  local now commit mode=full s
  [[ $file == off ]] && return
  ((fast)) && mode=fast
  ((${#only[@]})) && mode=only
  now=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  commit=$(git rev-parse --short HEAD 2>/dev/null || echo unknown)
  [[ -n $(git status --porcelain 2>/dev/null) ]] && commit+=-dirty
  mkdir -p "$(dirname "$file")" || return
  [[ -s $file ]] || printf 'time\trun\tcommit\tmode\tstage\tresult\tseconds\n' >"$file"
  for s in "${STAGES[@]}"; do
    [[ ${RESULT[$s]} == SKIP ]] && continue
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$now" "${RUN_DIR##*/}" "$commit" "$mode" "$s" \
      "${RESULT[$s]}" "${SECONDS_TAKEN[$s]}" >>"$file"
  done
}

echo
if ((dry)); then summary; exit 0; fi
summary | tee "$RUN_DIR/summary.txt"
ledger || echo "could not write the stage-time ledger" >&2
((fail)) && touch "$RUN_DIR/failed"
prune_runs
echo "Logs: $RUN_DIR"
((fail)) && exit 1
exit 0
