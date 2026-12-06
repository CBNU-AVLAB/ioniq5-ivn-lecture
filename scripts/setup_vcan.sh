#!/usr/bin/env bash
# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      setup_vcan.sh
# @brief     Wrapper that brings the virtual CAN (vcan0) up on the host
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)
#
# Brings the virtual CAN (vcan0) up. The actual work is done by
# vecu/scripts/setup_vcan.sh; this wrapper checks the usual causes of failure first.
#
# vcan0 disappears when WSL restarts. Run this again every time.
#
#     ./scripts/setup_vcan.sh              # vcan0
#     ./scripts/setup_vcan.sh vcan1        # when you want a different name

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
UPSTREAM="${REPO_ROOT}/vecu/scripts/setup_vcan.sh"

if [ ! -f "$UPSTREAM" ]; then
    echo "Error: vecu/ is empty. The submodule was never fetched."
    echo "    -> git submodule update --init --recursive"
    exit 1
fi

if [ -f /.dockerenv ]; then
    echo "Error: this was run inside a container. vcan is a host kernel module, so it does not work here."
    echo "    -> run ./scripts/setup_vcan.sh from an Ubuntu (WSL) terminal"
    exit 1
fi

# Recent WSL kernels ship vcan as a loadable module. Older ones do not have it at all.
if ! modinfo vcan >/dev/null 2>&1 && ! grep -qw vcan /proc/modules 2>/dev/null; then
    echo "Error: this kernel ($(uname -r)) has no vcan module."
    echo "    -> in PowerShell: wsl --update, then wsl --shutdown, then open Ubuntu again"
    exit 1
fi

exec bash "$UPSTREAM" "$@"
