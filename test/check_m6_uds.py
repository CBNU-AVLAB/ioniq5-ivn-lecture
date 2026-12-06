#!/usr/bin/env python3
# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      check_m6_uds.py
# @brief     Mission 6 self-check: security_key() and steer_request()
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)

"""
    .venv/bin/python test/check_m6_uds.py            # offline
    .venv/bin/python test/check_m6_uds.py --frames   # the requests as ISO-TP single frames
    .venv/bin/python test/check_m6_uds.py --live     # unlock the real ECU with your key
"""

import time

from _check import Report, live_ready, load, options

KEY_CASES = [("00000000", "5A5A5A5A"), ("12345678", "486E0C22"), ("A5A5A5A5", "FFFFFFFF"),
             ("C55D89A6", "9F07D3FC")]
STEER_CASES = [(90, "2F02000303 84"), (-90, "2F020003FC7C"), (0, "2F0200030000"), (480, "2F02000312C0")]


def main():
    args, path = options("m6_uds", __doc__)
    m = load(path, "security_key", "steer_request")
    rep = Report()

    rep.section("오프라인")
    for seed, want in KEY_CASES:
        got = rep.call(m.security_key, bytes.fromhex(seed))
        if got is None:
            break
        ok = isinstance(got, (bytes, bytearray)) and bytes(got) == bytes.fromhex(want)
        rep.check(ok, f"security_key({seed}) = {want} (결과 {got.hex().upper() if isinstance(got, (bytes, bytearray)) else got!r})",
                  "바이트마다 seed ^ 0x5A, 결과는 bytes 로 (bytes([...]))")
    req_done = True
    try:
        m.steer_request(0)
    except NotImplementedError:
        req_done = False
        rep.warn("steer_request() 는 아직 비어 있다 (3단계, 선택)", "채우면 여기서 같이 검사한다")
    if req_done:
        for deg, want in STEER_CASES:
            got = rep.call(m.steer_request, deg)
            if got is None:
                break
            want_b = bytes.fromhex(want)
            ok = isinstance(got, (bytes, bytearray)) and bytes(got) == want_b
            rep.check(ok, f"steer_request({deg}) = {want_b.hex(' ').upper()}",
                      "0.1 deg 단위 2바이트, big endian(높은 바이트 먼저), signed. CAN 신호와 순서가 반대다")

    if args.frames:
        rep.section("--frames (ISO-TP single frame 으로 0x7A0 에 실리면)")
        from lab.ivn import candump_line
        reqs = [bytes.fromhex("1003"), bytes.fromhex("2701"),
                bytes.fromhex("2702") + (m.security_key(bytes.fromhex("12345678")) or b"")]
        if req_done:
            reqs.append(m.steer_request(90))
        for req in reqs:
            frame = bytes([len(req)]) + req + bytes(8 - 1 - len(req))   # PCI = length, zero padding
            rep.info(f"{req.hex(' ').upper():<20} {candump_line(0x7A0, frame)}")
        rep.info("(seed 12 34 56 78 을 받았다고 가정한 key)")

    if args.live:
        rep.section("--live (ADA_S 를 내 key 로 잠금 해제)")
        if live_ready(rep):
            from lab import ivn
            ivn.uds("ADA_S", "10 01")
            ivn.uds("ADA_S", "10 03")
            seed = ivn.uds("ADA_S", "27 01")
            if rep.check(seed.ok, f"{seed}", "다른 테스터(웹 테스터 페이지 등)가 세션을 잡고 있지 않은지 확인"):
                key = rep.call(m.security_key, seed.response[2:6])
                if key is not None:
                    r = ivn.uds("ADA_S", bytes([0x27, 0x02]) + bytes(key))
                    rep.check(r.ok, f"{r}",
                              "7F 27 35 면 key 가 틀렸다(invalidKey). 오프라인 검사부터 통과시켜라")
                    if r.ok and req_done:
                        req = m.steer_request(-120)
                        r = ivn.uds("ADA_S", req)
                        time.sleep(1.2)
                        frames = ivn.listen(0.1, ids=[0x104])
                        pos = frames[-1].signals["encoder_pos"] if frames else None
                        rep.check(r.ok and pos is not None and abs(pos + 120) < 0.5,
                                  f"{r} -> 핸들 {pos} deg (기대 -120)", "steer_request() 를 다시 봐라")
                        ivn.uds("ADA_S", "2F 02 00 03 00 00")
                        time.sleep(1.0)
                        ivn.uds("ADA_S", "2F 02 00 00")
            ivn.uds("ADA_S", "10 01")

    rep.finish()


if __name__ == "__main__":
    main()
