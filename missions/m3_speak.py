#!/usr/bin/env python3
# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      m3_speak.py
# @brief     Mission 3 (speak): build the cansend string that turns the steering wheel
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)

"""
Mission 3 - speak. Guide: missions/m3_speak.md

    Level 2  steer_frame()   required   deg -> "101#........"
    Level 3  brake_frame()   optional   mm  -> "201#........"

The reverse of mission 2: 0x101 target_pos and 0x201 target_pos use the same layout as
0x104 / 0x204 (bits 0~31, Intel, signed; 1/60 deg and 0.01 mm). The frame is 4 bytes.

    .venv/bin/python missions/m3_speak.py
    .venv/bin/python test/check_m3_speak.py
"""

import time

import _path  # noqa: F401  (lets this file find lab/; leave it as is)
from lab import ivn


def steer_frame(deg):
    """Steering wheel angle (deg, left +) -> cansend string for 0x101, e.g. '101#18150000'."""
    # TODO (level 2): deg -> raw integer (divide by the scale, round) -> 4 bytes little endian
    #   -> hex text. raw.to_bytes(4, "little", signed=True).hex().upper() gives '18150000'.
    raise NotImplementedError


def brake_frame(mm):
    """Brake stroke (mm) -> cansend string for 0x201."""
    # TODO (level 3, optional): same as steer_frame(), for 0x201.
    raise NotImplementedError


def main():
    print("핸들을 왼쪽 90도 → 오른쪽 90도 → 가운데로. 클러스터를 보세요.")
    ivn.send("ADA_S_100", SON=1)                  # servo on, same as: cansend vcan0 100#E1F8FF
    for deg in (90, -90, 0):
        text = steer_frame(deg)
        print(f"  cansend vcan0 {text}")
        ivn.send_raw(text)
        time.sleep(1.0)
    ivn.send("ADA_S_100", SON=0)                  # hand the wheel back to the keyboard


if __name__ == "__main__":
    main()
