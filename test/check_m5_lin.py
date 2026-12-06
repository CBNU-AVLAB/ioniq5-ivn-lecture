#!/usr/bin/env python3
# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      check_m5_lin.py
# @brief     Mission 5 self-check: lin_pid() and lin_checksum()
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)

"""
    .venv/bin/python test/check_m5_lin.py           # offline
    .venv/bin/python test/check_m5_lin.py --live    # compare with the LIN frames of the body domain
"""

import time

from _check import Report, live_ready, load, options

PID_CASES = [(0x10, 0x50), (0x11, 0x11), (0x12, 0x92), (0x00, 0x80), (0x3C, 0x3C), (0x3D, 0x7D)]
# (pid, data hex, checksum)
CHECKSUM_CASES = [(0x50, "0000", 0xAF), (0x11, "00", 0xEE), (0x92, "00", 0x6D),
                  (0x50, "0c01", 0xA2), (0x92, "ffff", 0x6D)]


def main():
    args, path = options("m5_lin", __doc__)
    m = load(path, "lin_pid", "lin_checksum")
    rep = Report()

    rep.section("오프라인")
    for fid, want in PID_CASES:
        got = rep.call(m.lin_pid, fid)
        if got is None:
            break
        rep.check(got == want, f"lin_pid(0x{fid:02X}) = 0x{want:02X} (결과 {got if not isinstance(got, int) else f'0x{got:02X}'})",
                  "P0 = ID0^ID1^ID2^ID4 가 bit 6, P1 = not(ID1^ID3^ID4^ID5) 가 bit 7")
    sum_done = True
    try:
        m.lin_checksum(0x50, b"\x00")
    except NotImplementedError:
        sum_done = False
        rep.warn("lin_checksum() 은 아직 비어 있다 (3단계, 선택)", "채우면 여기서 같이 검사한다")
    if sum_done:
        for pid, data, want in CHECKSUM_CASES:
            got = rep.call(m.lin_checksum, pid, bytes.fromhex(data))
            if got is None:
                break
            rep.check(got == want, f"lin_checksum(0x{pid:02X}, {data}) = 0x{want:02X} (결과 {got if not isinstance(got, int) else f'0x{got:02X}'})",
                      "0xFF 를 넘으면 0xFF 를 빼고(캐리 되돌림), 마지막에 비트 반전 후 & 0xFF")

    if args.frames:
        rep.section("--frames")
        rep.info("LIN 프레임은 vcan0 에 없다. 웹 도구의 바디 페이지와 /api/lin 으로 본다.")

    if args.live:
        rep.section("--live (비상등을 켜고 LIN 1초)")
        if live_ready(rep):
            from lab import ivn
            ivn.body_switch("HAZARD", 1)
            time.sleep(0.3)
            frames = [f for f in ivn.listen_lin(1.0) if f.data is not None]
            ivn.body_switch("HAZARD", 0)
            if rep.check(bool(frames), f"LIN 프레임 {len(frames)}개 수신", "바디 도메인(BCM)이 켜져 있는지 확인"):
                wrong_pid = [f for f in frames if rep.call(m.lin_pid, f.id) != f.pid]
                rep.check(not wrong_pid, "모든 프레임의 PID 가 일치",
                          f"0x{wrong_pid[0].id:02X} 에서 틀렸다" if wrong_pid else "")
                if sum_done:
                    wrong = [f for f in frames if rep.call(m.lin_checksum, f.pid, f.data) != f.checksum]
                    rep.check(not wrong, "모든 프레임의 checksum 이 일치 (비상등 켜진 데이터 포함)",
                              f"PID 0x{wrong[0].pid:02X} data {wrong[0].data.hex()} 에서 틀렸다" if wrong else "")

    rep.finish()


if __name__ == "__main__":
    main()
