#!/usr/bin/env python3
# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      m1_listen.py
# @brief     Mission 1 (listen): who talks on the bus, and how often
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)

"""
Mission 1 - listen. Guide: missions/m1_listen.md

    Level 2  count_by_id()   required
    Level 3  period_ms()     optional

    .venv/bin/python missions/m1_listen.py          # run (./scripts/run_vecu.sh must be up)
    .venv/bin/python test/check_m1_listen.py        # check
"""

import _path  # noqa: F401  (lets this file find lab/; leave it as is)
from lab import ivn


def count_by_id(frames):
    """How many frames each CAN ID sent.

    frames: list of ivn.Frame (f.id is the CAN ID)  ->  {can_id: count}
    """
    counts = {}
    for f in frames:
        counts[f.id] = counts.get(f.id, 0) + 1
    return counts


def period_ms(frames, can_id):
    """Average time between two frames of `can_id`, in ms. None if it appears fewer than 2 times.

    f.t is the receive time in seconds.
    """
    times = [f.t for f in frames if f.id == can_id]
    if len(times) < 2:
        return None
    return (times[-1] - times[0]) / (len(times) - 1) * 1000.0


def main():
    frames = ivn.listen(1.0)
    counts = count_by_id(frames)
    names = {f.id: f.name for f in frames}
    print(f"1초 동안 받은 프레임: {len(frames)}개\n")
    print("  ID     이름          개수   주기")
    for can_id in sorted(counts):
        try:
            period = period_ms(frames, can_id)
            shown = f"{period:6.1f} ms" if period is not None else "     -"
        except NotImplementedError:
            shown = "  (3단계)"
        print(f"  0x{can_id:03X}  {names[can_id] or '-':<12} {counts[can_id]:4d}  {shown}")


if __name__ == "__main__":
    main()
