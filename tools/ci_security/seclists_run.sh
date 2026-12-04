#!/usr/bin/env bash
# Run one SecLists check and report its outcome (AES-SEC-003, AEMS-ADR-003).
# Usage: seclists_run.sh <label> <command> [args...]
#
# The command's exit status maps to the three outcomes of Catylist ADR-0007
# §2.3: 0 pass, 1 violation, anything else indeterminate (for example, the
# corpus could not be fetched). While SECLISTS_MODE is "report-only" (the
# default) the outcome goes to the job summary and an annotation and this
# script exits 0, so the checks never block a merge (ADR-0007 §2.5).
# SECLISTS_MODE=enforce returns the command's status; it is set only after the
# owner promotes the checks.
set -uo pipefail
(( $# >= 2 )) || { echo "usage: $0 <label> <command> [args...]" >&2; exit 2; }
label=$1
shift
"$@"
status=$?
case $status in
  0) outcome=pass ;;
  1) outcome=violation ;;
  *) outcome=indeterminate ;;
esac
mode=${SECLISTS_MODE:-report-only}
printf '%s: %s (exit %s, mode %s)\n' "$label" "$outcome" "$status" "$mode"
if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
  printf -- '- **%s**: %s (exit %s, %s)\n' "$label" "$outcome" "$status" "$mode" >> "$GITHUB_STEP_SUMMARY"
fi
if [[ $outcome != pass && -n "${GITHUB_ACTIONS:-}" ]]; then
  echo "::warning title=SecLists ${label}::${outcome}; see the job log and summary"
fi
if [[ $mode == enforce ]]; then
  exit "$status"
fi
exit 0
