#!/usr/bin/env python3
# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      m6_uds.py
# @brief     Mission 6 (UDS): unlock security access, then turn the wheel with 0x2F
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)

"""
Mission 6 - UDS. Guide: missions/m6_uds.md

    Level 2  security_key()    required   27 01 seed -> key  (level 1: seed XOR 5A 5A 5A 5A)
    Level 3  steer_request()   optional   deg -> 2F 02 00 03 <position>  (int16, big endian, 0.1 deg)

    .venv/bin/python missions/m6_uds.py
    .venv/bin/python test/check_m6_uds.py
"""

import time

import _path  # noqa: F401  (lets this file find lab/; leave it as is)
from lab import ivn

MASK = bytes([0x5A, 0x5A, 0x5A, 0x5A])


def security_key(seed):
    """4-byte seed (bytes) -> 4-byte key (bytes). Each byte: seed XOR 0x5A."""
    # TODO (level 2): XOR each seed byte with the MASK byte at the same position.
    #   bytes(...) turns a list of numbers into bytes.
    raise NotImplementedError


def steer_request(deg):
    """Steering wheel angle (deg) -> 0x2F request bytes for DID 0x0200, short term adjustment."""
    # TODO (level 3, optional): deg -> 0.1 deg units -> 2 bytes, big endian, signed.
    #   Put 2F 02 00 03 in front.
    raise NotImplementedError


def main():
    ecu = "ADA_S"
    print(ivn.uds(ecu, "10 03"))                          # Extended session
    seed = ivn.uds(ecu, "27 01")                          # ask for a seed
    print(seed)
    key = security_key(seed.response[2:6])                # 67 01 <seed 4 bytes>
    print(ivn.uds(ecu, bytes([0x27, 0x02]) + key))        # send the key -> 67 02 if right
    try:
        request = steer_request(90)
    except NotImplementedError:
        request = bytes.fromhex("2F 02 00 03 03 84")      # 90.0 deg written by hand
    print(ivn.uds(ecu, request))                          # the wheel turns
    time.sleep(1.5)
    print(ivn.uds(ecu, "2F 02 00 03 00 00"))              # back to the center
    time.sleep(1.5)
    print(ivn.uds(ecu, "2F 02 00 00"))                    # return control to the ECU
    print(ivn.uds(ecu, "10 01"))                          # Default session (locks again)


if __name__ == "__main__":
    main()
