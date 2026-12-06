#!/usr/bin/env python3
# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      check_m4_hack.py
# @brief     Mission 4 self-check: changing_ids() and max_gap_ms()
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)

"""
    .venv/bin/python test/check_m4_hack.py           # offline
    .venv/bin/python test/check_m4_hack.py --live    # move the wheel / cut an ECU's power for real
"""

import threading
import time

from _check import Report, live_ready, load, options

from lab.ivn import Frame


def synthetic():
    """0x104 changes, 0x105 never does, 0x204 goes silent for 300 ms."""
    frames = []
    for i in range(10):
        t = 1.0 + i * 0.01
        frames.append(Frame(t, 0x104, bytes([i, 0, 0, 0])))
        frames.append(Frame(t, 0x105, bytes([0x00, 0xF8, 0xFA])))
        if not 3 <= i <= 5:
            frames.append(Frame(t, 0x204, bytes(8)))
    frames.append(Frame(1.40, 0x204, bytes(8)))
    return frames


def main():
    args, path = options("m4_hack", __doc__)
    m = load(path, "changing_ids", "max_gap_ms")
    rep = Report()

    rep.section("오프라인")
    frames = synthetic()
    got = rep.call(m.changing_ids, frames)
    if got is not None:
        rep.check(set(got) == {0x104}, f"changing_ids = {{0x104}} (결과 {sorted(got)})",
                  "같은 데이터만 반복하는 ID(0x105, 0x204)는 빼야 한다")
    gap_done = True
    try:
        m.max_gap_ms(frames, 0x204)
    except NotImplementedError:
        gap_done = False
        rep.warn("max_gap_ms() 는 아직 비어 있다 (3단계, 선택)", "채우면 여기서 같이 검사한다")
    if gap_done:
        g = rep.call(m.max_gap_ms, frames, 0x204)
        rep.check(g is not None and abs(g - 310.0) < 1e-6, f"max_gap_ms(0x204) = 310 ms (결과 {g})",
                  "이웃한 두 프레임의 시각 차이 중 가장 큰 값, 초 -> ms 는 x1000")
        g = rep.call(m.max_gap_ms, frames, 0x104)
        rep.check(g is not None and abs(g - 10.0) < 1e-6, f"max_gap_ms(0x104) = 10 ms (결과 {g})",
                  "그 ID의 프레임만 골라야 한다")

    if args.frames:
        rep.section("--frames")
        rep.info("미션 4의 코드는 듣기만 한다. 리플레이는 터미널의 canplayer 로 한다.")

    if args.live:
        rep.section("--live")
        if live_ready(rep):
            from lab import ivn
            idle = ivn.listen(1.0)
            got = rep.call(m.changing_ids, idle)
            if got is not None:
                rep.check(not set(got) & {0x104, 0x204},
                          f"가만히 있을 때 바뀐 ID: {sorted(hex(i) for i in got)}",
                          "아무도 안 움직이면 0x104/0x204 는 그대로여야 한다")

            def turn():
                ivn.send("ADA_S_100", SON=1)
                ivn.send("ADA_S_101", target_pos=60)
            threading.Timer(0.3, turn).start()
            moving = ivn.listen(1.5)
            got = rep.call(m.changing_ids, moving)
            if got is not None:
                rep.check(0x104 in got, f"핸들을 돌리는 동안 바뀐 ID에 0x104 포함 ({sorted(hex(i) for i in got)})",
                          "changing_ids() 를 다시 봐라")
            ivn.send("ADA_S_101", target_pos=0)

            if gap_done:
                threading.Timer(0.5, ivn.power, ("ADA_B", False)).start()
                threading.Timer(1.5, ivn.power, ("ADA_B", True)).start()
                cut = ivn.listen(3.0, ids=[0x104, 0x204])
                g = rep.call(m.max_gap_ms, cut, 0x204)
                rep.check(g is not None and g > 500, f"ADA_B 전원을 1초 끊었을 때 0x204 최대 공백 {g} ms",
                          "max_gap_ms() 를 다시 봐라")
            time.sleep(0.5)
            ivn.send("ADA_S_100", SON=0)

    rep.finish()


if __name__ == "__main__":
    main()
