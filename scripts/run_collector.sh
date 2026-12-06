#!/usr/bin/env bash
# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      run_collector.sh
# @brief     Start the class leaderboard on the instructor's PC (http://localhost:8095)
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)
#
# Instructor only. Collects the laps the students' track servers send and shows one
# leaderboard for the class. Laps are kept in class_board.json in the repo root.
#
#     ./scripts/run_collector.sh
#
# Students then start their track server with this PC's address:
#     ./scripts/run_track.sh --collector http://<this PC's IP>:8095
#
# Inside WSL the port is not reachable from other PCs by default. See README
# "Class leaderboard" for the two ways around it (mirrored networking, or running
# lab/collector.py with Python on Windows).

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"
exec python3 -u lab/collector.py "$@"
