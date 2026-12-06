#!/usr/bin/env python3
# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      m8_drive.py
# @brief     Mission 8 (driving challenge): one lap of the figure-eight with CAN commands
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)

"""
Mission 8 - driving challenge. Guide: missions/m8_drive.md

    Level 2  the steering wheel angle for the two loops (STEER_LOOP)
    Level 3  faster and cleaner: speed, where to turn in, anything in drive()

    .venv/bin/python missions/m8_drive.py --sim     # simulator: a lap in a few seconds
    .venv/bin/python missions/m8_drive.py           # real vECU (run_vecu.sh + run_track.sh)
    .venv/bin/python test/check_m8_drive.py         # check (simulator)

Track (lab/track.py): loops of radius 10 m around (0, +20) and (0, -20), lane 5 m.
The car starts at the crossing (0, 0) heading 60 deg, toward the top loop.
"""

import sys

import _path  # noqa: F401  (lets this file find lab/; leave it as is)
from lab import car, challenge

NAME = "my-name"         # TODO: your name or team name on the leaderboard

SPEED = 15               # km/h
TURN_IN_Y = 14           # m, start turning this close to a loop (the loop starts at |y| = 15)
STEER_LOOP = 0           # TODO (level 2): steering wheel angle that follows a 10 m circle.
                         #   Try a few values with --sim, or work it out (missions/m8_drive.md).


def heading_is(s, deg, tol=4):
    """True if the car's heading is within `tol` degrees of `deg` (handles 180/-180)."""
    return abs((s.heading - deg + 180) % 360 - 180) < tol


def drive():
    car.gear("D")
    car.cruise(SPEED)
    car.wait(until=lambda s: s.y > TURN_IN_Y)                       # straight 1, up-right
    car.steer(STEER_LOOP, until=lambda s: heading_is(s, -60))       # top loop, turning left
    car.steer(0, until=lambda s: s.y < -TURN_IN_Y)                  # straight 2, through the crossing
    car.steer(-STEER_LOOP, until=lambda s: heading_is(s, 60))       # bottom loop, turning right
    car.steer(0)                                                    # back up to the finish line


if __name__ == "__main__":
    if "--sim" in sys.argv:
        challenge.simulate(drive, NAME)
    else:
        challenge.run(NAME, drive)
