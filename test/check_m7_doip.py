#!/usr/bin/env python3
# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      check_m7_doip.py
# @brief     Mission 7 self-check: doip_header() and diag_message()
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)

"""
    .venv/bin/python test/check_m7_doip.py            # offline
    .venv/bin/python test/check_m7_doip.py --frames   # the bytes that go into the TCP stream
    .venv/bin/python test/check_m7_doip.py --live     # talk to the DoIP gateway (TCP 13400)
"""

import socket

from _check import Report, live_ready, load, options

HEADER_CASES = [((0x8001, 7), "02FD800100000007"), ((0x0005, 7), "02FD000500000007"),
                ((0x8001, 0x10000), "02FD800100010000")]
DIAG_CASES = [((0x0E00, 0x1010, "22F190"), "02FD8001000000070E00101022F190"),
              ((0x0E00, 0x1030, "1003"), "02FD8001000000060E0010301003")]


def as_hex(b):
    return bytes(b).hex().upper() if isinstance(b, (bytes, bytearray)) else repr(b)


def recv_exact(sock, n):
    data = b""
    while len(data) < n:
        chunk = sock.recv(n - len(data))
        if not chunk:
            raise ConnectionError("gateway closed the connection")
        data += chunk
    return data


def read_message(sock):
    head = recv_exact(sock, 8)
    return int.from_bytes(head[2:4], "big"), recv_exact(sock, int.from_bytes(head[4:8], "big"))


def main():
    args, path = options("m7_doip", __doc__)
    m = load(path, "doip_header", "diag_message")
    rep = Report()

    rep.section("오프라인")
    for (ptype, length), want in HEADER_CASES:
        got = rep.call(m.doip_header, ptype, length)
        if got is None:
            break
        rep.check(as_hex(got) == want, f"doip_header(0x{ptype:04X}, {length}) = {want} (결과 {as_hex(got)})",
                  "02 FD, type 2바이트, length 4바이트, 모두 big endian")
    diag_done = True
    try:
        m.diag_message(0x0E00, 0x1010, b"")
    except NotImplementedError:
        diag_done = False
        rep.warn("diag_message() 는 아직 비어 있다 (3단계, 선택)", "채우면 여기서 같이 검사한다")
    if diag_done:
        for (sa, ta, uds), want in DIAG_CASES:
            got = rep.call(m.diag_message, sa, ta, bytes.fromhex(uds))
            if got is None:
                break
            rep.check(as_hex(got) == want, f"diag_message(0x{sa:04X}, 0x{ta:04X}, {uds}) = {want}",
                      "length 는 주소 4바이트 + UDS 길이. 결과 " + as_hex(got))

    def build(uds_hex):
        uds = bytes.fromhex(uds_hex)
        if diag_done:
            return bytes(m.diag_message(0x0E00, 0x1010, uds))
        return bytes(m.doip_header(0x8001, 4 + len(uds))) + bytes.fromhex("0E001010") + uds

    if args.frames:
        rep.section("--frames (TCP 로 보내는 바이트)")
        try:
            rep.info(f"22 F1 90 -> {build('22F190').hex(' ').upper()}")
            rep.info("CAN 이었다면    ->   vcan0  7A0   [8]  03 22 F1 90 00 00 00 00")
        except Exception as exc:                              # noqa: BLE001
            rep.info(f"(만들지 못함: {exc})")

    if args.live:
        rep.section("--live (DoIP 게이트웨이 127.0.0.1:13400)")
        if live_ready(rep):
            try:
                with socket.create_connection(("127.0.0.1", 13400), timeout=2) as sock:
                    body = bytes.fromhex("0E00 00 00000000")
                    head = rep.call(m.doip_header, 0x0005, len(body))
                    if head is not None:
                        sock.sendall(bytes(head) + body)
                        kind, payload = read_message(sock)
                        ok = rep.check(kind == 0x0006 and payload[4] == 0x10,
                                       f"routing activation -> 0x{kind:04X} code 0x{payload[4]:02X}",
                                       "헤더가 틀리면 게이트웨이가 0x0000 (NACK) 으로 답한다")
                        if ok:
                            sock.sendall(build("22F190"))
                            kind, payload = read_message(sock)
                            rep.check(kind == 0x8002, f"게이트웨이 ack 0x{kind:04X}", "0x8003 이면 주소가 틀렸다")
                            kind, payload = read_message(sock)
                            uds = payload[4:]
                            rep.check(kind == 0x8001 and uds[:3] == bytes.fromhex("62F190"),
                                      f"ECU 응답 {uds.hex(' ').upper()[:26]}... VIN {uds[3:].decode(errors='replace')}",
                                      "7F 22 21 이면 CAN 쪽 세션이 열려 있다. 잠시 후 다시")
            except OSError as exc:
                rep.bad(f"DoIP 연결 실패 ({exc})", "vECU가 DoIP 를 켜고 떠 있는지 확인 (./scripts/run_vecu.sh)")

    rep.finish()


if __name__ == "__main__":
    main()
