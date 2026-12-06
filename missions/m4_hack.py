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
    # TODO (level 2): for each ID, keep a set of the f.data values you saw.
    #   Return the IDs whose set has more than one value.
    raise NotImplementedError


def max_gap_ms(frames, can_id):
    """Longest time between two consecutive frames of `can_id`, in ms. None if fewer than 2."""
    # TODO (level 3, optional): the times of this ID, then the largest difference between
    #   two neighbours. zip(times, times[1:]) gives the neighbour pairs.
    raise NotImplementedError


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
