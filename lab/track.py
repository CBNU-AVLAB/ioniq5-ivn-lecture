# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      track.py
# @brief     Figure-eight track geometry and the lap judge of the driving challenge
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)

"""
Figure-eight track (one lane) and the judge that times a lap and counts lane departures.

Pure Python, no I/O: the arena server (lab/arena.py) and the offline simulator
(test/check_m8_drive.py) feed it the same vehicle poses.

Geometry (x east, y north, m; heading deg, 0 = east, counter-clockwise +)

            CP1 (0, 30)
          .-'''-.
         /  C1   \\            two loops of radius R around (0, ±D),
         \\       /            joined by two straights that cross at the origin
          T2   T1
            \\ /
             X  <- origin       start: on straight 1 heading 60 deg, just past the origin
            / \\                gate : middle of straight 1 (start and finish)
          T4   T3
         /  C2   \\
         \\       /
          '-...-'
            CP2 (0, -30)

  Driving order: straight 1 (up-right) -> top loop, turning left -> straight 2 (down-right,
  through the crossing) -> bottom loop, turning right -> back to the origin -> gate.
  The lap counts only if CP1 and CP2 were passed in that order.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

# ── track ─────────────────────────────────────────────────────────────
D = 20.0                 # m, loop centers at (0, +D) and (0, -D)
R = 10.0                 # m, loop radius (centerline)
LANE = 5.0               # m, lane width
ALPHA = math.asin(R / D)                   # half angle between the two straights
LT = math.sqrt(D * D - R * R)              # origin -> tangent point
LOOP = math.pi + 2 * ALPHA                 # angle turned in each loop (240 deg)
H0 = 90.0 - math.degrees(ALPHA)            # heading of straight 1 (60 deg)
LENGTH = 4 * LT + 2 * R * LOOP             # lap length along the centerline

# ── car (IONIQ 5, pose is the rear axle like the vECU model) ────────────
CAR_FRONT = 3.85         # m, rear axle -> front bumper
CAR_REAR = 0.79          # m, rear axle -> rear bumper
CAR_HALF_W = 0.95        # m

# ── rules ─────────────────────────────────────────────────────────────
TIME_LIMIT_S = 120.0     # a lap not finished by then is DNF
LOST_M = 12.0            # this far from the centerline the run is over (DNF)
START_S = 1.0            # start position along the centerline
GATE_S = LT / 2          # start / finish gate (middle of straight 1)


def _build(step: float = 0.25) -> List[Tuple[float, float, float]]:
    """Centerline as (x, y, heading_rad) points, `step` m apart, by driving a turtle."""
    pts = []
    x = y = 0.0
    h = math.radians(H0)

    def straight(length):
        nonlocal x, y
        n = int(round(length / step))
        for _ in range(n):
            pts.append((x, y, h))
            x += length / n * math.cos(h)
            y += length / n * math.sin(h)

    def arc(turn):                                   # turn > 0: left
        nonlocal x, y, h
        n = int(round(R * abs(turn) / step))
        dh = turn / n
        for _ in range(n):
            pts.append((x, y, h))
            mid = h + dh / 2
            chord = 2 * R * math.sin(abs(dh) / 2)
            x += chord * math.cos(mid)
            y += chord * math.sin(mid)
            h += dh

    straight(LT)
    arc(+LOOP)
    straight(2 * LT)
    arc(-LOOP)
    straight(LT)
    return pts


CENTERLINE = _build()


def point_at(s: float) -> Tuple[float, float, float]:
    """(x, y, heading_deg) of the centerline at distance s from the origin."""
    i = int(round(s / LENGTH * len(CENTERLINE))) % len(CENTERLINE)
    x, y, h = CENTERLINE[i]
    return x, y, math.degrees(h)


def _gate(s: float):
    """A line across the lane at s: (center, along-track unit vector, half length)."""
    x, y, h = point_at(s)
    h = math.radians(h)
    return (x, y), (math.cos(h), math.sin(h)), LANE / 2 + 1.0


START_POSE = point_at(START_S)
GATES = {"finish": _gate(GATE_S),
         "cp1": _gate(LT + R * LOOP / 2),
         "cp2": _gate(3 * LT + R * LOOP + R * LOOP / 2)}


def distance_to_centerline(x: float, y: float) -> float:
    best = float("inf")
    n = len(CENTERLINE)
    for i in range(n):
        ax, ay, _ = CENTERLINE[i]
        bx, by, _ = CENTERLINE[(i + 1) % n]
        dx, dy = bx - ax, by - ay
        t = ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)
        t = 0.0 if t < 0 else 1.0 if t > 1 else t
        d = math.hypot(x - ax - t * dx, y - ay - t * dy)
        if d < best:
            best = d
    return best


def car_corners(x: float, y: float, heading_deg: float):
    h = math.radians(heading_deg)
    c, s = math.cos(h), math.sin(h)
    out = []
    for fwd, side in ((CAR_FRONT, CAR_HALF_W), (CAR_FRONT, -CAR_HALF_W),
                      (-CAR_REAR, -CAR_HALF_W), (-CAR_REAR, CAR_HALF_W)):
        out.append((x + fwd * c - side * s, y + fwd * s + side * c))
    return out


def off_lane(x: float, y: float, heading_deg: float) -> bool:
    """True if any corner of the car is outside the lane."""
    return any(distance_to_centerline(cx, cy) > LANE / 2
               for cx, cy in car_corners(x, y, heading_deg))


def _crossed(gate, p0, p1) -> bool:
    """True if the move p0 -> p1 crossed the gate line going forward."""
    (gx, gy), (tx, ty), half = gate
    a = (p0[0] - gx) * tx + (p0[1] - gy) * ty        # signed distance along the track
    b = (p1[0] - gx) * tx + (p1[1] - gy) * ty
    if not (a < 0 <= b):
        return False
    f = a / (a - b)
    cx, cy = p0[0] + f * (p1[0] - p0[0]), p0[1] + f * (p1[1] - p0[1])
    lateral = (cx - gx) * -ty + (cy - gy) * tx
    return abs(lateral) <= half


# ── judge ─────────────────────────────────────────────────────────────
@dataclass
class Result:
    name: str
    finished: bool
    time_s: float
    departures: int
    reason: str = ""                     # why it was not finished

    def rank_key(self) -> tuple:
        """Leaderboard order: finished first, then fewer departures, then a shorter lap."""
        return (0, self.departures, self.time_s) if self.finished else (1, 0, -self.time_s)


@dataclass
class Judge:
    """idle -> armed (run started) -> running (start gate crossed) -> done."""

    state: str = "idle"
    name: str = ""
    t_start: float = 0.0
    elapsed: float = 0.0
    departures: int = 0
    out: bool = False
    passed: List[str] = field(default_factory=list)
    result: Optional[Result] = None
    _last: Optional[Tuple[float, float]] = None

    def arm(self, name: str) -> None:
        self.__init__()                                  # forget the previous run
        self.state, self.name = "armed", name

    def abort(self, reason: str = "중단") -> Optional[Result]:
        if self.state in ("armed", "running"):
            return self._finish(False, reason)
        return None

    def _finish(self, finished: bool, reason: str = "") -> Result:
        self.state = "done"
        self.result = Result(self.name, finished, round(self.elapsed, 2), self.departures, reason)
        return self.result

    def update(self, x: float, y: float, heading: float, t: float) -> Optional[Result]:
        """Feed one pose (t in seconds, any clock). Returns the Result when the run ends."""
        p0, self._last = self._last, (x, y)
        if self.state == "armed":
            if p0 is not None and _crossed(GATES["finish"], p0, (x, y)):
                self.state, self.t_start = "running", t
            return None
        if self.state != "running":
            return None

        self.elapsed = t - self.t_start
        out = off_lane(x, y, heading)
        if out and not self.out:
            self.departures += 1
        self.out = out
        for cp in ("cp1", "cp2"):
            if cp not in self.passed and _crossed(GATES[cp], p0, (x, y)):
                if cp == "cp1" or "cp1" in self.passed:
                    self.passed.append(cp)
        if self.passed == ["cp1", "cp2"] and _crossed(GATES["finish"], p0, (x, y)):
            return self._finish(True)
        if self.elapsed > TIME_LIMIT_S:
            return self._finish(False, f"시간 초과 ({TIME_LIMIT_S:.0f}초)")
        if distance_to_centerline(x, y) > LOST_M:
            return self._finish(False, "코스 아웃")
        return None

    def snapshot(self) -> dict:
        r = self.result
        return {"state": self.state, "name": self.name, "elapsed": round(self.elapsed, 2),
                "departures": self.departures, "out": self.out, "passed": list(self.passed),
                "result": None if r is None else dict(r.__dict__)}


def geometry() -> dict:
    """What the track page needs to draw the track."""
    return {"centerline": [(round(x, 3), round(y, 3)) for x, y, _ in CENTERLINE],
            "lane": LANE, "length": round(LENGTH, 1), "start": START_POSE,
            "gates": {k: {"center": c, "along": a, "half": h} for k, (c, a, h) in GATES.items()},
            "car": {"front": CAR_FRONT, "rear": CAR_REAR, "half_w": CAR_HALF_W},
            "rules": {"time_limit_s": TIME_LIMIT_S}}
