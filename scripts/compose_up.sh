# shellcheck shell=bash
# Sourced by scripts/stack_smoke.sh once it has defined `dc` (its Compose command).
#
#   compose_up LOG [ARG...]
#
# runs `dc up -d ARG...` with its output in LOG and returns its status. On nerdctl the CNI
# portmap plugin can race to create its iptables chain as the proxy starts, and the start then
# fails with "CHAIN_USER_ADD failed (File exists)" though nothing is wrong with the stack. That
# failure, and only that one, is retried: the half-started stack is taken down and started
# again, up to COMPOSE_UP_TRIES times in all (default 3).
compose_up() {
  local log=$1 try=1 tries=${COMPOSE_UP_TRIES:-3}
  shift
  until dc up -d "$@" >"$log" 2>&1; do
    if ((try >= tries)) || ! grep -q 'CHAIN_USER_ADD failed (File exists)' "$log"; then
      return 1
    fi
    echo "INFO  start $try of $tries hit the CNI port-map race; starting again"
    dc down -v >/dev/null 2>&1
    try=$((try + 1))
  done
}
