#!/usr/bin/env bash
# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      run_track.sh
# @brief     Start the driving challenge track server (http://127.0.0.1:8090)
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)
#
# Shows the figure-eight track, judges each lap and keeps the leaderboard (board.json).
# The vECU and its web tools (./scripts/run_vecu.sh) have to be running too.
#
#     ./scripts/run_track.sh               # then open http://localhost:8090 in Windows

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [ ! -x "${REPO_ROOT}/.venv/bin/python" ]; then
    echo "Error: .venv is missing."
    echo "    -> ./scripts/smoke_test.sh"
    exit 1
fi

cd "$REPO_ROOT"
exec .venv/bin/python -u -m lab.arena "$@"
