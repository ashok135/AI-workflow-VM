#!/usr/bin/env bash
set -euo pipefail
source /home/opc/team/_ssh_common.sh

TARGET="${1:-all}"
wake_one() {
  local vm="$1"
  validate_vm "$vm"
  out="$(ssh_retry "$vm" "echo AWAKE && uptime -p")"
  echo "[$vm] $out"
}

if [ "$TARGET" = "all" ]; then
  for v in vm1 vm2 vm3 vm4; do
    wake_one "$v"
  done
else
  wake_one "$TARGET"
fi
