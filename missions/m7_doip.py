#!/usr/bin/env python3
# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      m7_doip.py
# @brief     Mission 7 (DoIP): send the same 22 F1 90 over Ethernet (TCP 13400)
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)

"""
Mission 7 - DoIP. Guide: missions/m7_doip.md

    Level 2  doip_header()    required   8-byte DoIP header
    Level 3  diag_message()   optional   whole diagnostic message (header + addresses + UDS)

    02 FD  <payload type, 2 bytes>  <payload length, 4 bytes>  <payload>
    Every number here is big endian (most significant byte first) - unlike the dbc signals.

    .venv/bin/python missions/m7_doip.py
    .venv/bin/python test/check_m7_doip.py
"""

import socket

import _path  # noqa: F401  (lets this file find lab/; leave it as is)

TESTER = 0x0E00              # our logical address
ADA_S = 0x1010               # steering ECU's logical address
ROUTING_ACTIVATION = 0x0005
DIAG_MESSAGE = 0x8001


def doip_header(payload_type, length):
    """DoIP header: version 02, its inverse FD, payload type (2 bytes), length (4 bytes)."""
    # TODO (level 2): 02 FD, then payload_type as 2 bytes and length as 4 bytes, big endian.
    raise NotImplementedError


def diag_message(source, target, uds):
    """Diagnostic message 0x8001: header + source address (2) + target address (2) + UDS bytes."""
    # TODO (level 3, optional): payload = source (2) + target (2) + uds.
    #   Then the header for DIAG_MESSAGE with len(payload) in front of it.
    raise NotImplementedError


def recv_exact(sock, n):
    """TCP is a byte stream: one recv() may return less than asked. Read exactly n bytes."""
    data = b""
    while len(data) < n:
        chunk = sock.recv(n - len(data))
        if not chunk:
            raise ConnectionError("the gateway closed the connection")
        data += chunk
    return data


def read_message(sock):
    """Read one DoIP message -> (payload type, payload)."""
    head = recv_exact(sock, 8)
    payload_type = int.from_bytes(head[2:4], "big")
    length = int.from_bytes(head[4:8], "big")
    return payload_type, recv_exact(sock, length)


def main():
    with socket.create_connection(("127.0.0.1", 13400), timeout=2) as sock:
        # 1) routing activation: "I am tester 0x0E00"
        body = TESTER.to_bytes(2, "big") + bytes([0x00]) + bytes(4)
        sock.sendall(doip_header(ROUTING_ACTIVATION, len(body)) + body)
        kind, payload = read_message(sock)
        print(f"routing activation -> type 0x{kind:04X}, code 0x{payload[4]:02X} (0x10 = OK)")

        # 2) the same UDS request as on CAN: 22 F1 90 (read VIN)
        try:
            message = diag_message(TESTER, ADA_S, bytes.fromhex("22F190"))
        except NotImplementedError:
            message = doip_header(DIAG_MESSAGE, 7) + bytes.fromhex("0E00 1010 22F190")
        print("보냄:", message.hex(" ").upper())
        sock.sendall(message)
        while True:
            kind, payload = read_message(sock)
            print(f"받음: type 0x{kind:04X}  {payload.hex(' ').upper()}")
            if kind == DIAG_MESSAGE:                    # 8002 is only the gateway's ack
                uds = payload[4:]
                print("VIN:", uds[3:].decode(errors="replace"))
                break


if __name__ == "__main__":
    main()
