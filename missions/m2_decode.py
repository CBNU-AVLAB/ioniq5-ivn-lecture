#!/usr/bin/env python3
# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      m2_decode.py
# @brief     Mission 2 (decode): turn the bytes of 0x104 / 0x204 into degrees and mm
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)

"""
Mission 2 - decode. Guide: missions/m2_decode.md

    Level 2  steer_deg()   required   0x104 encoder_pos -> steering wheel angle (deg)
    Level 3  brake_mm()    optional   0x204 encoder_pos -> brake stroke (mm)

From the dbc (also on the frame builder page):
    0x104 encoder_pos : bits 0~31, Intel (little endian), signed, scale 1/60 deg
    0x204 encoder_pos : bits 0~31, Intel (little endian), signed, scale 0.01 mm

    .venv/bin/python missions/m2_decode.py
    .venv/bin/python test/check_m2_decode.py
"""

import _path  # noqa: F401  (lets this file find lab/; leave it as is)
from lab import ivn


def steer_deg(data):
    """0x104 data (bytes) -> steering wheel angle in deg (left +)."""
    # TODO (level 2): bytes 0~3 -> signed integer (little endian) -> multiply by the scale.
    #   int.from_bytes(..., "little", signed=True) does the first part.
    raise NotImplementedError


def brake_mm(data):
    """0x204 data (bytes) -> brake stroke in mm."""
    # TODO (level 3, optional): same as steer_deg(), with the 0x204 scale.
    raise NotImplementedError


def main():
    print("핸들을 돌려 보세요 (클러스터 페이지에서 K → ←/→). Ctrl-C로 끝.")
    try:
        while True:
            frames = ivn.listen(0.2, ids=[0x104, 0x204])
            last = {f.id: f for f in frames}
            if 0x104 not in last:
                print("0x104가 안 보인다. ./scripts/run_vecu.sh 가 떠 있나?")
                continue
            line = f"{last[0x104].candump()}  ->  steer {steer_deg(last[0x104].data):+8.2f} deg"
            if 0x204 in last:
                try:
                    line += f"   brake {brake_mm(last[0x204].data):6.2f} mm"
                except NotImplementedError:
                    pass
            print(line)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
