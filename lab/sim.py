# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      sim.py
# @brief     Offline car for the driving challenge: car.py commands on a virtual clock
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)

"""
A car that runs car.py commands without vcan0 or the vECU, on a virtual clock, so a whole
lap is simulated in a few seconds. Used by `missions/m8_drive.py --sim` and
`test/check_m8_drive.py`.

It reuses the vECU's own models so the result is close to the real run:
  * ioniq5_vecu.models.servo.ServoModel  - steering (±480 deg, 720 deg/s) and brake
                                           (0~170 mm, 240 mm/s), same limits as vecu/config.py
  * console/vehicle_model.VehicleModel   - speed and the kinematic bicycle pose
Each command is still encoded with the dbc, so the frames it would send can be listed.

Not modelled: bus and stream latency (a few tens of ms), the vECU's 10 ms control period.
The real run can therefore differ slightly. The real run is what counts.
"""

from __future__ import annotations

import sys
from typing import Callable, List, Optional, Tuple

import lab
from lab import car as _carmod
from lab.car import CRUISE_PERIOD_S, State, _Car

sys.path.insert(0, str(lab.REPO_ROOT / "vecu" / "console"))
from vehicle_model import VehicleModel                 # noqa: E402  (vecu/console)
from ioniq5_vecu.bus import CanBus, load_database      # noqa: E402
from ioniq5_vecu.models.servo import ServoModel        # noqa: E402

DT = 0.01                    # physics step, s


class SimCar(_Car):
    def __init__(self, on_step: Optional[Callable[[State, float], None]] = None,
                 verbose: bool = True) -> None:
        super().__init__()
        self.verbose = verbose
        self.t = 0.0
        self.on_step = on_step
        self.steer_servo = ServoModel(-480.0, 480.0, 720.0)
        self.brake_servo = ServoModel(0.0, 170.0, 240.0)
        self.accel_pct = 0.0
        self.gear_now = "P"
        self.model = VehicleModel(max_kmh=180.0)
        self.frames: List[Tuple[float, str, str]] = []      # (t, cansend text, message name)
        self._encoder = CanBus.__new__(CanBus)               # encode only, never opens a bus
        self._encoder.db = load_database()
        self._cruise_due = 0.0
        self._refresh()

    # ── time ──────────────────────────────────────────────────────────
    def _clock(self) -> float:
        return self.t

    def _sleep(self, seconds: float) -> None:
        end = self.t + seconds
        while self.t < end - 1e-9:
            self._step(min(DT, end - self.t))

    def _step(self, dt: float) -> None:
        self.t += dt
        steer = self.steer_servo.step(dt)
        brake = self.brake_servo.step(dt)
        self.model.step(dt, self.accel_pct, brake, 170.0, self.gear_now, steer)
        self._refresh()
        if self._cruise is not None and self.t >= self._cruise_due:
            self._cruise_due = self.t + CRUISE_PERIOD_S
            self._cruise_update(CRUISE_PERIOD_S)
        if self.on_step is not None:
            self.on_step(self._state, self.t)

    def _refresh(self) -> None:
        import math
        m = self.model
        self._state = State(m.speed_kmh, self.steer_servo.position, self.brake_servo.position,
                            self.accel_pct, self.gear_now, m.x, m.y,
                            math.degrees(m.heading), True)

    # ── what the vECU would do with each frame ────────────────────────
    def state(self) -> State:
        return self._state

    def _send(self, name: str, **signals) -> None:
        frame = self._encoder.encode(name, signals, fill_defaults=True)
        text = f"{frame.arbitration_id:03X}#{bytes(frame.data).hex().upper()}"
        self.frames.append((self.t, text, name))
        if self.verbose:
            shown = "  ".join(f"{k}={v:g}" for k, v in signals.items())
            print(f"[sim {self.t:6.2f}s] cansend vcan0 {text:<22} {name}  {shown}")
        if name == "ADA_S_100":
            self.steer_servo.set_enabled(bool(signals["SON"]))
        elif name == "ADA_S_101":
            self.steer_servo.set_target(signals["target_pos"])
        elif name == "ADA_B_200":
            self.brake_servo.set_enabled(bool(signals["SON"]))
        elif name == "ADA_B_201":
            self.brake_servo.set_target(signals["target_pos"])
        elif name == "ADE_A_311":
            self.accel_pct = signals["APS_OVR_PERCENT_VALUE"] if signals["OVR__PERCENT"] else 0.0

    def _cruise_start(self) -> None:
        self._cruise_due = self.t + CRUISE_PERIOD_S       # driven by _step, no thread

    def gear(self, g: str) -> None:
        g = g.upper()
        if g not in ("P", "R", "N", "D"):
            raise ValueError("gear must be one of P, R, N, D")
        self.gear_now = g
        if self.verbose:
            print(f"[sim {self.t:6.2f}s] gear {g}")

    def reset(self, x: float = 0.0, y: float = 0.0, heading: float = 0.0) -> None:
        import math
        self.model.reset_pose(x, y, math.radians(heading))
        self._refresh()


def install(sim: SimCar) -> None:
    """Make `from lab import car` drive this simulated car."""
    _carmod.use(sim)
