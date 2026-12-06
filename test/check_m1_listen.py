#!/usr/bin/env python3
# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      check_m1_listen.py
# @brief     Mission 1 self-check: count_by_id() and period_ms()
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)

"""
    .venv/bin/python test/check_m1_listen.py           # offline
    .venv/bin/python test/check_m1_listen.py --live    # also on the real bus
"""

from _check import Report, live_ready, load, options

from lab.ivn import Frame


def synthetic():
    """0x104 every 10 ms (5 frames), 0x400 every 100 ms (2 frames), interleaved."""
    frames = [Frame(1.000 + i * 0.010, 0x104, bytes(8)) for i in range(5)]
    frames.insert(2, Frame(1.015, 0x400, bytes(2)))
    frames.append(Frame(1.115, 0x400, bytes(2)))
    return frames


def main():
    args, path = options("m1_listen", __doc__)
    m = load(path, "count_by_id", "period_ms")
    rep = Report()

    rep.section("오프라인")
    frames = synthetic()
    counts = rep.call(m.count_by_id, frames)
    if counts is not None:
        rep.check(counts == {0x104: 5, 0x400: 2},
                  f"count_by_id: 0x104 5개, 0x400 2개 (결과 {counts})",
                  "ID마다 1씩 더해서 {ID: 개수} 딕셔너리를 돌려줘야 한다")
        rep.check(rep.call(m.count_by_id, []) == {}, "count_by_id: 빈 목록이면 빈 딕셔너리",
                  "처음에 빈 딕셔너리로 시작했나?")
    period_done = True
    try:
        m.period_ms(frames, 0x104)
    except NotImplementedError:
        period_done = False
        rep.warn("period_ms() 는 아직 비어 있다 (3단계, 선택)", "채우면 여기서 같이 검사한다")
    if period_done:
        p = rep.call(m.period_ms, frames, 0x104)
        rep.check(p is not None and abs(p - 10.0) < 1e-6, f"period_ms(0x104) = 10.0 ms (결과 {p})",
                  "(마지막 시각 - 처음 시각) / (개수 - 1), 초를 ms로 바꾸려면 x1000")
        p = rep.call(m.period_ms, frames, 0x400)
        rep.check(p is not None and abs(p - 100.0) < 1e-6, f"period_ms(0x400) = 100.0 ms (결과 {p})",
                  "다른 ID의 프레임이 섞여 있다. 그 ID의 시각만 골라야 한다")
        rep.check(rep.call(m.period_ms, frames, 0x999) is None, "period_ms: 없는 ID면 None",
                  "프레임이 2개 미만이면 None 을 돌려줘라")

    if args.frames:
        rep.section("--frames")
        rep.info("미션 1은 듣기만 한다. 보내는 프레임이 없다.")

    if args.live:
        rep.section("--live (1초 동안 vcan0)")
        if live_ready(rep):
            from lab import ivn
            frames = ivn.listen(1.0)
            counts = rep.call(m.count_by_id, frames) or {}
            n104 = counts.get(0x104, 0)
            rep.check(80 <= n104 <= 120, f"0x104 이 1초에 {n104}개 (기대 약 100개, 10 ms 주기)",
                      "count_by_id() 를 다시 보거나, vECU가 떠 있는지 확인")
            n400 = counts.get(0x400, 0)
            rep.check(8 <= n400 <= 12, f"0x400 이 1초에 {n400}개 (기대 약 10개, 100 ms 주기)",
                      "count_by_id() 를 다시 봐라")
            if period_done:
                p = rep.call(m.period_ms, frames, 0x104)
                rep.check(p is not None and 8.0 <= p <= 12.0, f"0x104 주기 {p} ms (기대 약 10 ms)",
                          "period_ms() 를 다시 봐라")

    rep.finish()


if __name__ == "__main__":
    main()
