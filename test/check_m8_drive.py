#!/usr/bin/env python3
# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      check_m8_drive.py
# @brief     Mission 8 self-check: one simulated (or real) lap of drive()
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)

"""
    .venv/bin/python test/check_m8_drive.py            # one lap in the simulator
    .venv/bin/python test/check_m8_drive.py --frames   # the CAN frames drive() sends
    .venv/bin/python test/check_m8_drive.py --live     # one judged lap on the real vECU
"""

from _check import Report, live_ready, load, options


def judge(rep, r, where):
    if r is None:
        return
    if not rep.check(r["finished"], f"{where}: 완주 ({r['time_s']:.2f}초, 이탈 {r['departures']}회)"
                     if r["finished"] else f"{where}: 완주 실패 - {r['reason']}",
                     "코스 아웃이면 STEER_LOOP 값부터, 시간 초과면 속도와 until 조건을 봐라"):
        return
    if r["departures"]:
        rep.warn(f"{where}: 차선 이탈 {r['departures']}회 (순위는 이탈 횟수가 먼저다)",
                 "--sim 으로 돌려 보며 속도를 낮추거나 꺾기 시작하는 위치(TURN_IN_Y)를 바꿔 봐라")
    else:
        rep.ok(f"{where}: 이탈 없이 완주 ({r['time_s']:.2f}초)")


def main():
    args, path = options("m8_drive", __doc__)
    m = load(path, "drive")
    rep = Report()
    from lab import challenge

    rep.section("시뮬레이터 (오프라인)")
    if getattr(m, "NAME", "my-name") == "my-name":
        rep.warn("NAME 이 아직 my-name 이다", "기록판에 올라갈 이름으로 바꿔라")
    try:
        result, sim = challenge.simulate(m.drive, getattr(m, "NAME", "sim"), verbose=False)
    except Exception as exc:                                  # noqa: BLE001
        rep.bad(f"drive() 실행 중 예외 - {type(exc).__name__}: {exc}", "위 줄의 오류를 고쳐라")
        result, sim = None, None
    judge(rep, result, "시뮬레이터")

    if args.frames and sim is not None:
        rep.section("--frames (drive() 가 보낸 명령 프레임, 시뮬레이터 시각)")
        for t, text, name in sim.frames[:20]:
            rep.info(f"{t:6.2f}s  cansend vcan0 {text:<22} {name}")
        if len(sim.frames) > 20:
            rep.info(f"... 외 {len(sim.frames) - 20}개 (cruise 가 0x311 을 계속 조절한다)")

    if args.live:
        rep.section("--live (실제 vECU 와 트랙 서버)")
        if live_ready(rep):
            judge(rep, challenge.run(getattr(m, "NAME", "noname"), m.drive), "실제 주행")

    rep.finish()


if __name__ == "__main__":
    main()
