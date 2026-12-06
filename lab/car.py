# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      car.py
# @brief     Drive the virtual IONIQ5 with CAN commands (mission API)
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)

"""
Drive the car with a few lines. Every call puts real command frames on vcan0 and prints
them, so "my code -> frame -> the car moves" is visible in one place.

    from lab import car
    car.gear("D")
    car.accel(30, for_s=2.0)                     # 30 % throttle, keep it for 2 s
    car.steer(-90, for_s=1.5)                    # steering wheel 90 deg to the right
    car.steer(0)
    car.brake(60, until=lambda s: s.speed < 1)   # 60 mm brake stroke until stopped
    car.cruise(20)                               # hold 20 km/h (adjusts the accelerator itself)

Rules
  * A command holds until the next one (like a foot on a pedal). `for_s` and `until` only
    decide how long this line waits before the next line runs.
  * One foot: accel() releases the brake, brake() releases the accelerator.
  * cruise(kmh) keeps adjusting the accelerator (0x311) about 10 times a second until the
    next accel() / brake() / stop(). Only the first frame is printed.
  * Units: steer in steering-wheel degrees (left +, ±480), brake in mm of pedal stroke
    (0~170), accel in % (0~100), speed in km/h.
  * When the script ends, the accelerator is released. Steering and brake stay where they are.

Frames used (vecu/dbc)
  0x100 / 0x200  servo on (SON=1)   - sent once, before the first steer / brake
  0x101 / 0x201  target position    - steer / brake
  0x311          accelerator override (OVR__PERCENT, APS_OVR_PERCENT_VALUE)
The gear is not on the CAN matrix; it goes to the web tools (/api/gear). The state
(speed, position, ...) is computed by the web tools from the ECU feedback (/stream).
"""

from __future__ import annotations

import atexit
import threading
import time
from dataclasses import dataclass
from typing import Callable, Optional

from lab import ivn

STEER_LIMIT = 480.0      # deg, ADA-S servo limit
BRAKE_LIMIT = 170.0      # mm, ADA-B servo limit
WAIT_LIMIT_S = 60.0      # an `until` that never comes true gives up after this
CRUISE_PERIOD_S = 0.1    # cruise control update period
POLL_S = 0.02            # how often `until` is evaluated


class RunOver(Exception):
    """Raised inside wait() when the challenge judge has already ended the run."""


class Cruise:
    """PI speed controller: speed error (km/h) -> accelerator %. Shared with the simulator."""

    KP, KI, MAX_PCT = 3.0, 1.5, 60.0

    def __init__(self, target_kmh: float) -> None:
        self.target = target_kmh
        self.integral = 0.0

    def step(self, speed_kmh: float, dt: float) -> float:
        err = self.target - speed_kmh
        self.integral = max(-20.0, min(20.0, self.integral + err * dt))
        return max(0.0, min(self.MAX_PCT, self.KP * err + self.KI * self.integral))


@dataclass
class State:
    """What the car is doing now (from the web tools, about 30 times a second)."""

    speed: float = 0.0          # km/h, always >= 0
    steer_deg: float = 0.0      # steering wheel angle, left +
    brake_mm: float = 0.0
    accel_pct: float = 0.0
    gear: str = "P"
    x: float = 0.0              # m, east
    y: float = 0.0              # m, north
    heading: float = 0.0        # deg, 0 = east, counter-clockwise +
    connected: bool = False     # the web tools receive ECU frames

    def __str__(self) -> str:
        return (f"{self.speed:5.1f} km/h  gear {self.gear}  steer {self.steer_deg:+6.1f} deg  "
                f"accel {self.accel_pct:4.1f} %  brake {self.brake_mm:5.1f} mm  "
                f"pos ({self.x:6.1f}, {self.y:6.1f}) m  heading {self.heading:+6.1f} deg")


class _Car:
    def __init__(self) -> None:
        self.verbose = True
        self._state = State()
        self._fresh = threading.Event()
        self._servo_on = {"ADA_S": False, "ADA_B": False}
        self._accel = 0.0
        self._brake = 0.0
        self._reader: Optional[threading.Thread] = None
        self._cruise: Optional[Cruise] = None
        self._cruise_thread: Optional[threading.Thread] = None
        self.interrupt: Optional[Callable[[], bool]] = None    # set by lab/challenge.py

    # ── time (the simulator replaces these) ──────────────────────────
    def _clock(self) -> float:
        return time.monotonic()

    def _sleep(self, seconds: float) -> None:
        time.sleep(seconds)

    # ── state ─────────────────────────────────────────────────────────
    def _read_stream(self) -> None:
        for s in ivn.stream("/stream"):
            self._state = State(s["speed"], s["steer_deg"], s["brake_mm"], s["accel_pct"],
                                s["gear"], s["x_m"], s["y_m"], s["heading_deg"], s["connected"])
            self._fresh.set()

    def state(self) -> State:
        if self._reader is None:
            ivn.api_get("/api/health")           # fails with a clear message if not running
            self._reader = threading.Thread(target=self._read_stream, name="car-state",
                                            daemon=True)
            self._reader.start()
            if not self._fresh.wait(3.0):
                raise SystemExit("Error: no vehicle state from the web tools\n"
                                 "    -> is ./scripts/run_vecu.sh running?")
            if not self._state.connected:
                print("[car] warning: the web tools see no ECU frames (is the vECU running?)")
        return self._state

    # ── frames ────────────────────────────────────────────────────────
    def _send(self, name: str, **signals) -> None:
        frame = ivn.send(name, **signals)
        if self.verbose:
            shown = "  ".join(f"{k}={v:g}" for k, v in signals.items())
            print(f"[car] cansend vcan0 {ivn.cansend_string(frame.id, frame.data):<22} "
                  f"{name}  {shown}")

    def _servo(self, node: str) -> None:
        if not self._servo_on[node]:
            self._send(f"{node}_{'100' if node == 'ADA_S' else '200'}", SON=1)
            self._servo_on[node] = True

    def _set_accel(self, pct: float, quiet: bool = False) -> None:
        verbose = self.verbose
        self.verbose = verbose and not quiet
        try:
            self._send("ADE_A_311", OVR__PERCENT=1 if pct > 0 else 0, APS_OVR_PERCENT_VALUE=pct)
        finally:
            self.verbose = verbose
        self._accel = pct

    # ── cruise control ────────────────────────────────────────────────
    def _cruise_update(self, dt: float) -> None:
        c = self._cruise
        if c is None:
            return
        pct = round(c.step(self._state.speed, dt), 1)
        if abs(pct - self._accel) >= 1.0 or (pct == 0) != (self._accel == 0):
            self._set_accel(pct, quiet=True)

    def _cruise_loop(self) -> None:
        while self._cruise is not None:
            self._cruise_update(CRUISE_PERIOD_S)
            time.sleep(CRUISE_PERIOD_S)

    def _cruise_start(self) -> None:
        if self._cruise_thread is None or not self._cruise_thread.is_alive():
            self._cruise_thread = threading.Thread(target=self._cruise_loop, name="car-cruise",
                                                   daemon=True)
            self._cruise_thread.start()

    def cruise(self, kmh: float, for_s=None, until=None) -> bool:
        self.state()
        kmh = max(0.0, float(kmh))
        if self._brake > 0:
            self._set_brake(0.0)                     # one foot
        self._cruise = Cruise(kmh)
        if self.verbose:
            print(f"[car] cruise {kmh:g} km/h   (0x311 is adjusted automatically from now on)")
        self._cruise_update(CRUISE_PERIOD_S)
        self._cruise_start()
        return self.wait(for_s, until)

    def _set_brake(self, mm: float) -> None:
        self._servo("ADA_B")
        self._send("ADA_B_201", target_pos=mm)
        self._brake = mm

    # ── waiting ───────────────────────────────────────────────────────
    def wait(self, for_s: Optional[float] = None,
             until: Optional[Callable[[State], bool]] = None,
             timeout: float = WAIT_LIMIT_S) -> bool:
        """Wait `for_s` seconds, or until `until(state)` is true. False if it timed out."""
        self.state()
        if for_s is not None:
            end = self._clock() + for_s
            while (rest := end - self._clock()) > 0:
                self._check_interrupt()
                self._sleep(min(POLL_S, rest))
        if until is None:
            return True
        end = self._clock() + timeout
        while self._clock() < end:
            self._check_interrupt()
            if until(self._state):
                return True
            self._sleep(POLL_S)
        print(f"[car] warning: the `until` condition did not come true within {timeout:g} s")
        return False

    def _check_interrupt(self) -> None:
        if self.interrupt is not None and self.interrupt():
            raise RunOver

    # ── commands ──────────────────────────────────────────────────────
    def gear(self, g: str) -> None:
        g = g.upper()
        if g not in ("P", "R", "N", "D"):
            raise ValueError("gear must be one of P, R, N, D")
        self.state()
        ivn.api_post("/api/gear", {"gear": g})
        if self.verbose:
            print(f"[car] gear {g}   (not on the CAN matrix: /api/gear)")

    def steer(self, deg: float, for_s=None, until=None) -> bool:
        self.state()
        deg = max(-STEER_LIMIT, min(STEER_LIMIT, float(deg)))
        self._servo("ADA_S")
        self._send("ADA_S_101", target_pos=deg)
        return self.wait(for_s, until)

    def accel(self, pct: float, for_s=None, until=None) -> bool:
        self.state()
        pct = max(0.0, min(100.0, float(pct)))
        self._cruise = None
        if pct > 0 and self._brake > 0:
            self._set_brake(0.0)                     # one foot
        self._set_accel(pct)
        return self.wait(for_s, until)

    def brake(self, mm: float, for_s=None, until=None) -> bool:
        self.state()
        mm = max(0.0, min(BRAKE_LIMIT, float(mm)))
        if mm > 0:
            self._cruise = None
        if mm > 0 and self._accel > 0:
            self._set_accel(0.0)                     # one foot
        self._set_brake(mm)
        return self.wait(for_s, until)

    def stop(self) -> bool:
        """Brake hard until the car stands still."""
        return self.brake(BRAKE_LIMIT, until=lambda s: s.speed < 0.1)

    def reset(self, x: float = 0.0, y: float = 0.0, heading: float = 0.0) -> None:
        """Put the car back at (x, y) facing `heading` (speed is kept)."""
        ivn.api_post("/api/vehicle/reset", {"x_m": x, "y_m": y, "heading_deg": heading})

    def release(self) -> None:
        """Hand the car back to the keyboard: accelerator off, both servos off (SON=0)."""
        self._cruise = None
        if self._accel > 0:
            self._set_accel(0.0)
        for node, ctrl in (("ADA_S", "ADA_S_100"), ("ADA_B", "ADA_B_200")):
            if self._servo_on[node]:
                self._send(ctrl, SON=0)
                self._servo_on[node] = False

    def _at_exit(self) -> None:
        self._cruise = None
        if self._accel > 0:
            try:
                self._set_accel(0.0)
            except Exception:                        # noqa: BLE001 - exiting anyway
                pass


_car = _Car()
atexit.register(lambda: _car._at_exit())


# Module-level API. Each call looks _car up at call time, so the offline simulator can
# swap in its own car (use()) without the mission file noticing.
def gear(g):                                  return _car.gear(g)
def steer(deg, for_s=None, until=None):       return _car.steer(deg, for_s, until)
def accel(pct, for_s=None, until=None):       return _car.accel(pct, for_s, until)
def brake(mm, for_s=None, until=None):        return _car.brake(mm, for_s, until)
def cruise(kmh, for_s=None, until=None):      return _car.cruise(kmh, for_s, until)
def wait(for_s=None, until=None, timeout=WAIT_LIMIT_S): return _car.wait(for_s, until, timeout)
def stop():                                   return _car.stop()
def state():                                  return _car.state()
def reset(x=0.0, y=0.0, heading=0.0):         return _car.reset(x, y, heading)
def release():                                return _car.release()


def quiet(on: bool = True) -> None:
    """Stop printing every frame (for long driving scripts)."""
    _car.verbose = not on


def use(car) -> None:
    """Replace the car behind the module API (the offline simulator does this)."""
    global _car
    _car = car
