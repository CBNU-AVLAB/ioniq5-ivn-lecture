# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      __init__.py
# @brief     Lab helpers: bus access (ivn) and the driving API (car)
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)

"""
Lab helpers shared by the missions.

  lab.ivn  listen to / send on vcan0, UDS and LIN through the vECU web tools
  lab.car  drive the car with CAN commands (car.gear, car.accel, car.steer, car.brake)

Everything here goes through what the vECU exposes to any outside program: vcan0 with the
dbc (vecu/dbc), and the web tool HTTP API (vecu/docs/web_api.md). Nothing reaches inside
the vECU.
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
VECU_SRC = REPO_ROOT / "vecu" / "src"

# ioniq5_vecu (the bus wrapper and the dbc loader) lives in the vecu submodule.
if str(VECU_SRC) not in sys.path:
    sys.path.insert(0, str(VECU_SRC))
