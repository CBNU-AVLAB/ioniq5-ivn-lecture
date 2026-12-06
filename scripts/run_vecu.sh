#!/usr/bin/env bash
# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      run_vecu.sh
# @brief     Wrapper that starts the vECU and its web tools (http://127.0.0.1:8088)
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)
#
# Starts the vECU and the web tools in containers, in the foreground. Ctrl-C stops and
# removes them. The actual work is done by vecu/scripts/run_docker.sh.
#
#     ./scripts/run_vecu.sh                # then open http://localhost:8088 in Windows

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
UPSTREAM="${REPO_ROOT}/vecu/scripts/run_docker.sh"

if [ ! -f "$UPSTREAM" ]; then
    echo "Error: vecu/ is empty. The submodule was never fetched."
    echo "    -> git submodule update --init --recursive"
    exit 1
fi

exec bash "$UPSTREAM" "$@"
