#!/usr/bin/env bash
set -uo pipefail
source /home/opc/team/_ssh_common.sh
ssh_retry vm1 'export XDG_RUNTIME_DIR="/run/user/$(id -u)"; systemctl --user is-active --quiet beetlejuice-bot.service || systemctl --user restart beetlejuice-bot.service; systemctl --user is-active --quiet hermes-gateway.service || systemctl --user restart hermes-gateway.service; echo "VM1_OK BEETLE=$(systemctl --user is-active beetlejuice-bot.service) HERMES=$(systemctl --user is-active hermes-gateway.service)"' >> /tmp/keep_vm1.log 2>&1 || true
