#!/usr/bin/env bash
# Run on Oracle. Query the VM2 AGY CLI; never infer live quota from memory.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/_ssh_common.sh"

RESULT="$(ssh_retry vm2 'timeout 25 /data/home/.local/bin/agy usage' 2>&1)" || {
  echo "AGY_QUOTA_UNKNOWN: VM2 query failed: $RESULT" >&2
  exit 1
}
if ! printf '%s\n' "$RESULT" | grep -q 'Five Hour Limit Remaining'; then
  echo "AGY_QUOTA_UNKNOWN: unexpected CLI response" >&2
  exit 1
fi
printf '%s\n' "$RESULT"
