# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      challenge.py
# @brief     Run one lap of the driving challenge, on the real vECU or in the simulator
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)

"""
    challenge.run("team-01", drive)     # real vECU: needs run_vecu.sh and run_track.sh
    challenge.simulate(drive)           # offline, a few seconds, nothing else needed

Both put the car at the start (standing still, brake held), start the judge, call your
drive(), and wait until the lap is judged. The lap timer starts when the car crosses the
start gate, not when drive() is called.
"""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
from typing import Callable, Optional

from lab import car, track

ARENA = "http://127.0.0.1:8090"
STOPPED_S = 3.0          # after drive() returns, a car standing still this long ends the run


def _arena(path: str, body: Optional[dict] = None) -> dict:
    req = urllib.request.Request(ARENA + path)
    if body is not None:
        req.data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.loads(r.read())
    except urllib.error.URLError:
        raise SystemExit("Error: the track server does not answer on " + ARENA + "\n"
                         "    -> start it in another terminal: ./scripts/run_track.sh") from None


def _print_result(r: dict) -> None:
    print()
    if r["finished"]:
        print(f"완주! 차선 이탈 {r['departures']}회, 랩 타임 {r['time_s']:.2f}초 "
              f"(순위: 이탈이 적은 순, 같으면 빠른 순)")
    else:
        print(f"완주 실패: {r['reason']} ({r['time_s']:.1f}초, 이탈 {r['departures']}회)")


def _prepare() -> None:
    """Stop, center the steering wheel, then put the car at the start with the brake held.
    The wheel stays where the previous run left it (SON stays on), so center it here."""
    car.stop()
    car.steer(0, until=lambda s: abs(s.steer_deg) < 0.5)
    x, y, h = track.START_POSE
    car.reset(x, y, h)


def run(name: str, drive: Callable[[], None]) -> dict:
    """One judged lap on the real vECU. Returns the result dict."""
    _arena("/api/track")                                  # is the track server up?
    print(f"[challenge] {name}: 출발 위치로 이동")
    _prepare()
    time.sleep(0.3)                                       # let the pose reset land
    _arena("/api/run", {"name": name})
    print("[challenge] 시작. 출발선을 지나는 순간부터 시간을 잰다")

    done = threading.Event()                              # the judge ended the run

    def watch():
        while not done.is_set():
            try:
                if _arena("/api/status")["state"] == "done":
                    done.set()
            except SystemExit:
                return
            time.sleep(0.2)
    threading.Thread(target=watch, daemon=True).start()
    car._car.interrupt = done.is_set                      # stop drive() as soon as it is judged
    try:
        try:
            drive()
        except car.RunOver:
            pass
        still_since = None
        while True:
            live = _arena("/api/status")
            if live["state"] == "done":
                break
            if car.state().speed < 0.1:
                still_since = still_since or time.monotonic()
                if time.monotonic() - still_since > STOPPED_S:
                    _arena("/api/abort", {"reason": "drive() 가 끝났는데 차가 멈춰 있다"})
            else:
                still_since = None
            time.sleep(0.1)
    except BaseException:
        _arena("/api/abort", {"reason": "코드가 중간에 멈췄다"})
        car._car.interrupt = None
        car.stop()
        raise
    finally:
        done.set()
    car._car.interrupt = None
    car.stop()
    result = _arena("/api/status")["result"]
    _print_result(result)
    return result


def simulate(drive: Callable[[], None], name: str = "sim", verbose: bool = True):
    """One judged lap in the simulator. Returns (result dict, SimCar)."""
    from lab.sim import SimCar, install

    judge = track.Judge()
    poses = []

    def on_step(s, t):
        if int(round(t * 100)) % 5 == 0:                 # judge at 20 Hz, like the stream
            poses.append((t, s.x, s.y, s.heading, s.speed))
            judge.update(s.x, s.y, s.heading, t)

    sim = SimCar(on_step=on_step, verbose=verbose)
    previous = car._car
    install(sim)
    x, y, h = track.START_POSE
    sim.reset(x, y, h)
    sim.verbose = False
    sim._set_brake(170.0)                                 # standing at the start, brake held
    sim.frames.clear()
    sim.verbose = verbose
    judge.arm(name)
    judge.update(x, y, h, 0.0)

    class _Done(Exception):
        pass

    def stop_when_done(s, t):
        on_step(s, t)
        if judge.state == "done":
            raise _Done

    sim.on_step = stop_when_done
    try:
        drive()
        still = 0.0
        while judge.state != "done":                      # drive() returned: keep rolling
            sim._sleep(0.05)
            still = still + 0.05 if sim.state().speed < 0.1 else 0.0
            if still > STOPPED_S:
                judge.abort("drive() 가 끝났는데 차가 멈춰 있다")
            if sim.t > track.TIME_LIMIT_S + 5:
                judge.abort("시간 초과")
    except _Done:
        pass
    finally:
        car.use(previous)                                 # the real car again
    result = judge.snapshot()["result"]
    sim.poses = poses
    if verbose:
        _print_result(result)
    return result, sim
