#!/usr/bin/env python3
# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      m4_hack.py
# @brief     Mission 4 (hack): find the ID that moves, and notice an ECU that went silent
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)

"""
Mission 4 - hack. Guide: missions/m4_hack.md

    Level 2  changing_ids()   required   which IDs changed their data (what cansniffer does)
    Level 3  max_gap_ms()     optional   the longest silence of one ID (timeout detection)

    .venv/bin/python missions/m4_hack.py
    .venv/bin/python test/check_m4_hack.py
"""

import _path  # noqa: F401  (lets this file find lab/; leave it as is)
from lab import ivn


def changing_ids(frames):
    """CAN IDs whose data took more than one value in `frames`  ->  set of IDs."""
    seen = {}
    for f in frames:
        seen.setdefault(f.id, set()).add(f.data)
    return {can_id for can_id, values in seen.items() if len(values) > 1}


def max_gap_ms(frames, can_id):
    """Longest time between two consecutive frames of `can_id`, in ms. None if fewer than 2."""
    times = [f.t for f in frames if f.id == can_id]
    if len(times) < 2:
        return None
    return max(b - a for a, b in zip(times, times[1:])) * 1000.0


def main():
    print("3초 동안 듣는다. 그동안 클러스터에서 핸들이나 페달을 움직여 보세요 (K → 방향키).")
    frames = ivn.listen(3.0)
    names = {f.id: f.name for f in frames}
    moved = changing_ids(frames)
    if not moved:
        print("값이 바뀐 ID가 없다. 아무것도 안 움직였나?")
    for can_id in sorted(moved):
        print(f"  값이 바뀐 ID: 0x{can_id:03X}  {names[can_id] or ''}")
    try:
        for can_id in (0x104, 0x204, 0x314):
            gap = max_gap_ms(frames, can_id)
            print(f"  0x{can_id:03X} 최대 공백: {gap:.1f} ms" if gap else f"  0x{can_id:03X} 없음")
    except NotImplementedError:
        pass


if __name__ == "__main__":
    main()
