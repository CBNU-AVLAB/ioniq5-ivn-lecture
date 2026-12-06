#!/usr/bin/env python3
# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      m5_lin.py
# @brief     Mission 5 (LIN): protected ID and enhanced checksum of a LIN frame
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)

"""
Mission 5 - LIN. Guide: missions/m5_lin.md

    Level 2  lin_pid()        required   6-bit frame ID -> protected ID (2 parity bits on top)
    Level 3  lin_checksum()   optional   enhanced checksum (LIN 2.x)

    P0 = ID0 ^ ID1 ^ ID2 ^ ID4            (bit 6)
    P1 = not (ID1 ^ ID3 ^ ID4 ^ ID5)      (bit 7)

    .venv/bin/python missions/m5_lin.py
    .venv/bin/python test/check_m5_lin.py
"""

import _path  # noqa: F401  (lets this file find lab/; leave it as is)
from lab import ivn


def lin_pid(frame_id):
    """6-bit LIN frame ID (0x00~0x3F) -> protected ID (8 bits)."""
    bit = [(frame_id >> i) & 1 for i in range(6)]      # bit[0] = ID0 ... bit[5] = ID5
    # TODO (level 2): p0 and p1 from the formulas above (^ is XOR, "not" of a bit is 1 - x),
    #   then put p0 at bit 6 and p1 at bit 7:  frame_id | (p0 << 6) | (p1 << 7)
    raise NotImplementedError


def lin_checksum(pid, data):
    """Enhanced checksum: add the PID and every data byte; whenever the sum passes 0xFF,
    subtract 0xFF (carry wraps around). Invert the 8 bits at the end."""
    # TODO (level 3, optional): follow the three steps in the docstring.
    raise NotImplementedError


def main():
    print("바디 페이지(body.html)에서 비상등이나 전조등을 켜 보세요. 1초 동안 LIN을 듣는다.\n")
    print("  ID    PID(stream) PID(mine)  data      checksum(stream) checksum(mine)")
    for f in ivn.listen_lin(1.0):
        if f.data is None:
            print(f"  0x{f.id:02X}  응답 없음 (publisher {f.publisher} 전원 꺼짐?)")
            continue
        try:
            mine = f"0x{lin_checksum(f.pid, f.data):02X}"
        except NotImplementedError:
            mine = "(3단계)"
        print(f"  0x{f.id:02X}  0x{f.pid:02X}        0x{lin_pid(f.id):02X}       "
              f"{f.data.hex(' '):<9} 0x{f.checksum:02X}             {mine}")


if __name__ == "__main__":
    main()
