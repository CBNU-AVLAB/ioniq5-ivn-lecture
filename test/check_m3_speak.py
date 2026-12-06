#!/usr/bin/env python3
# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      check_m3_speak.py
# @brief     Mission 3 self-check: steer_frame() and brake_frame()
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)

"""
    .venv/bin/python test/check_m3_speak.py            # offline
    .venv/bin/python test/check_m3_speak.py --frames   # your frames, as candump shows them
    .venv/bin/python test/check_m3_speak.py --live     # send them and read the feedback back
"""

import time

from _check import Report, live_ready, load, options

STEER_CASES = [(90, "101#18150000"), (-90, "101#E8EAFFFF"), (0, "101#00000000"),
               (480, "101#80700000"), (-480, "101#808FFFFF"), (0.5, "101#1E000000")]
BRAKE_CASES = [(60, "201#70170000"), (170, "201#68420000"), (0, "201#00000000"), (12.34, "201#D2040000")]


def same(got, want):
    return isinstance(got, str) and got.strip().upper() == want


def run_cases(rep, fn, cases, hint):
    for value, want in cases:
        got = rep.call(fn, value)
        if got is None:
            return
        rep.check(same(got, want), f"{fn.__name__}({value}) = {want} (결과 {got!r})", hint)


def main():
    args, path = options("m3_speak", __doc__)
    m = load(path, "steer_frame", "brake_frame")
    rep = Report()

    rep.section("오프라인")
    run_cases(rep, m.steer_frame, STEER_CASES,
              "ID 101#, 4바이트, little endian, signed, 1/60 deg 단위. 음수만 틀리면 signed=True")
    brake_done = True
    try:
        m.brake_frame(0)
    except NotImplementedError:
        brake_done = False
        rep.warn("brake_frame() 는 아직 비어 있다 (3단계, 선택)", "채우면 여기서 같이 검사한다")
    if brake_done:
        run_cases(rep, m.brake_frame, BRAKE_CASES, "ID 201#, 0.01 mm 단위")

    if args.frames:
        from lab.ivn import candump_line, parse_cansend
        rep.section("--frames (candump 으로 보면)")
        for deg in (90, -90, 0):
            try:
                rep.info(f"steer {deg:+4d} deg  {candump_line(*parse_cansend(m.steer_frame(deg)))}")
            except Exception as exc:                          # noqa: BLE001
                rep.info(f"steer {deg:+4d} deg  (만들지 못함: {exc})")

    if args.live:
        rep.section("--live (내 프레임으로 핸들을 돌린다)")
        if live_ready(rep):
            from lab import ivn
            ivn.send("ADA_S_100", SON=1)
            for deg in (90, -45):
                text = rep.call(m.steer_frame, deg)
                if text is None:
                    break
                try:
                    ivn.send_raw(text)
                except ValueError as exc:
                    rep.bad(f"{text!r} 를 보낼 수 없다 ({exc})", "'101#18150000' 형식이어야 한다")
                    break
                time.sleep(1.0)
                frames = ivn.listen(0.1, ids=[0x104])
                got = frames[-1].signals["encoder_pos"] if frames else None
                rep.check(got is not None and abs(got - deg) < 0.5,
                          f"cansend vcan0 {text} -> vECU 피드백 {got} deg (기대 {deg})",
                          "오프라인 검사부터 통과시켜라")
            ivn.send("ADA_S_101", target_pos=0)
            time.sleep(1.0)
            ivn.send("ADA_S_100", SON=0)

    rep.finish()


if __name__ == "__main__":
    main()
