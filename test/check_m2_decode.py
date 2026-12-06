#!/usr/bin/env python3
# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      check_m2_decode.py
# @brief     Mission 2 self-check: steer_deg() and brake_mm()
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)

"""
    .venv/bin/python test/check_m2_decode.py           # offline
    .venv/bin/python test/check_m2_decode.py --live    # turn the real wheel and compare with the dbc
"""

import time

from _check import Report, live_ready, load, options

# (data hex, expected) - written out by hand on purpose; the ruler must not use the dbc.
STEER_CASES = [("1815000018150000", 90.0), ("E8EAFFFFE8EAFFFF", -90.0),
               ("0000000000000000", 0.0), ("80700000", 480.0), ("1E000000", 0.5)]
BRAKE_CASES = [("7017000070170000", 60.0), ("68420000", 170.0), ("01000000", 0.01)]


def run_cases(rep, fn, cases, unit, hint):
    for data, want in cases:
        got = rep.call(fn, bytes.fromhex(data))
        if got is None:
            return
        rep.check(abs(got - want) < 1e-6, f"{fn.__name__}({data[:8]}...) = {want:g} {unit} (결과 {got})",
                  hint)


def main():
    args, path = options("m2_decode", __doc__)
    m = load(path, "steer_deg", "brake_mm")
    rep = Report()

    rep.section("오프라인")
    run_cases(rep, m.steer_deg, STEER_CASES, "deg",
              "음수가 틀리면 signed=True, 크기가 틀리면 바이트 순서(little)와 스케일(1/60)을 봐라")
    brake_done = True
    try:
        m.brake_mm(bytes(8))
    except NotImplementedError:
        brake_done = False
        rep.warn("brake_mm() 는 아직 비어 있다 (3단계, 선택)", "채우면 여기서 같이 검사한다")
    if brake_done:
        run_cases(rep, m.brake_mm, BRAKE_CASES, "mm", "0x204 의 스케일은 0.01 mm 다")

    if args.frames:
        rep.section("--frames")
        rep.info("미션 2는 해석만 한다. 보내는 프레임이 없다.")

    if args.live:
        rep.section("--live (핸들을 120도로 돌려서 0x104 를 비교)")
        if live_ready(rep):
            from lab import ivn
            ivn.send("ADA_S_100", SON=1)
            ivn.send("ADA_S_101", target_pos=120)
            time.sleep(1.0)
            frames = ivn.listen(0.1, ids=[0x104])
            ivn.send("ADA_S_101", target_pos=0)
            time.sleep(1.0)
            ivn.send("ADA_S_100", SON=0)
            if rep.check(bool(frames), "0x104 수신", "vECU가 떠 있는지 확인"):
                f = frames[-1]
                want = f.signals["encoder_pos"]
                got = rep.call(m.steer_deg, f.data)
                if got is not None:
                    rep.check(abs(got - want) < 0.02,
                              f"{f.candump().strip()} -> 내 해석 {got:.2f} deg, dbc {want:.2f} deg", "오프라인 검사부터 통과시켜라")

    rep.finish()


if __name__ == "__main__":
    main()
