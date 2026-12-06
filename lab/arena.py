#!/usr/bin/env python3
# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      arena.py
# @brief     Track server of the driving challenge: judge, live view and leaderboard (:8090)
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)

"""
Track server. Start it with ./scripts/run_track.sh, open http://localhost:8090.

    vECU web tools /stream (pose, 30 Hz) --> Judge (lab/track.py) --> /api/live (page)
                                                                 \\-> board.json (leaderboard)

It reads the vehicle pose from the vECU web tools' public stream only, and sends nothing on
the bus. The car is driven by the student's code (lab/car.py, lab/challenge.py).

  GET  /                  track page (lab/web/track.html)
  GET  /api/track         track geometry and rules
  GET  /api/live          SSE, 20 Hz: pose + judge state
  GET  /api/status        judge state (one shot)
  GET  /api/board         leaderboard (best run per name)
  POST /api/run           {"name": "..."}  start judging a run
  POST /api/abort         {"reason": "..."} end the current run as not finished

With --collector http://<instructor IP>:8095 every judged lap is also sent to the class
leaderboard on the instructor's PC (lab/collector.py). Sending happens in the background;
if it fails, the lap is still on this laptop's board.
"""

from __future__ import annotations

import argparse
import json
import socket
import threading
import urllib.request
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import lab
from lab import ivn, track

WEB = Path(__file__).resolve().parent / "web"
BOARD_FILE = lab.REPO_ROOT / "board.json"
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8"}


class Arena:
    def __init__(self, collector: str = "") -> None:
        self.collector = collector.rstrip("/")
        self.sent = ""                          # result of the last send to the collector
        self.lock = threading.Lock()
        self.judge = track.Judge()
        self.pose = {"x": 0.0, "y": 0.0, "heading": 0.0, "speed": 0.0, "steer": 0.0,
                     "connected": False}
        self.board = json.loads(BOARD_FILE.read_text()) if BOARD_FILE.exists() else []

    # ── vehicle state from the vECU web tools ─────────────────────────
    def follow(self) -> None:
        while True:
            try:
                for s in ivn.stream("/stream"):
                    self._on_state(s)
            except (SystemExit, OSError):
                with self.lock:
                    self.pose["connected"] = False
                time.sleep(1.0)                    # vECU not up yet, try again

    def _on_state(self, s: dict) -> None:
        with self.lock:
            self.pose = {"x": s["x_m"], "y": s["y_m"], "heading": s["heading_deg"],
                         "speed": s["speed"], "steer": s["steer_deg"],
                         "connected": s["connected"]}
            result = self.judge.update(s["x_m"], s["y_m"], s["heading_deg"], time.monotonic())
            if result is not None:
                self._record(result)

    def _record(self, result: track.Result) -> None:
        self.board.append({**result.__dict__,
                           "at": datetime.now().strftime("%H:%M:%S")})
        BOARD_FILE.write_text(json.dumps(self.board, ensure_ascii=False, indent=1))
        if self.collector:
            threading.Thread(target=self._submit, args=(dict(result.__dict__),), daemon=True).start()

    # ── class leaderboard on the instructor's PC ──────────────────────
    def _submit(self, lap: dict) -> None:
        req = urllib.request.Request(self.collector + "/api/submit",
                                     data=json.dumps({**lap, "host": socket.gethostname()}).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=3) as r:
                r.read()
            self.sent = f"반 기록판 전송 완료 ({datetime.now():%H:%M:%S})"
        except OSError as exc:
            self.sent = f"반 기록판 전송 실패: {exc}"
        print(f"[track] {self.sent}")

    def check_collector(self) -> bool:
        try:
            with urllib.request.urlopen(self.collector + "/api/ping", timeout=3) as r:
                return json.loads(r.read()).get("service") == "ivn-class-board"
        except (OSError, ValueError):
            return False

    # ── API ───────────────────────────────────────────────────────────
    def live(self) -> dict:
        with self.lock:
            return {"pose": dict(self.pose), "judge": self.judge.snapshot(),
                    "collector": {"url": self.collector, "sent": self.sent}}

    def status(self) -> dict:
        with self.lock:
            return self.judge.snapshot()

    def start(self, name: str) -> dict:
        name = str(name).strip()[:24] or "noname"
        with self.lock:
            self.judge.arm(name)
            return self.judge.snapshot()

    def abort(self, reason: str) -> dict:
        with self.lock:
            result = self.judge.abort(str(reason)[:60] or "중단")
            if result is not None:
                self._record(result)
            return self.judge.snapshot()

    def best(self) -> list:
        """Best run per name: finished runs by (departures, lap time), then the rest."""
        best = {}
        for r in self.board:
            key = track.Result(r["name"], r["finished"], r["time_s"], r["departures"]).rank_key()
            if r["name"] not in best or key < best[r["name"]][0]:
                best[r["name"]] = (key, r)
        tries = {}
        for r in self.board:
            tries[r["name"]] = tries.get(r["name"], 0) + 1
        return [{**r, "tries": tries[r["name"]]} for _, r in sorted(best.values(), key=lambda v: v[0])]


def make_handler(arena: Arena):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _json(self, code: int, obj) -> None:
            body = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = self.path.split("?", 1)[0]
            try:
                if path == "/api/live":
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Cache-Control", "no-cache")
                    self.end_headers()
                    while True:
                        self.wfile.write(b"data: " + json.dumps(arena.live()).encode() + b"\n\n")
                        self.wfile.flush()
                        time.sleep(0.05)
                elif path == "/api/track":
                    self._json(200, track.geometry())
                elif path == "/api/status":
                    self._json(200, arena.status())
                elif path == "/api/board":
                    self._json(200, arena.best())
                else:
                    name = "track.html" if path == "/" else path.lstrip("/")
                    fp = (WEB / name).resolve()
                    if fp.parent != WEB or not fp.is_file():
                        self._json(404, {"error": "not found"})
                        return
                    body = fp.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", TYPES.get(fp.suffix, "application/octet-stream"))
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                return

        def do_POST(self):
            path = self.path.split("?", 1)[0]
            length = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(min(length, 4096)) or b"{}")
            except ValueError:
                self._json(400, {"error": "body must be JSON"})
                return
            if path == "/api/run":
                self._json(200, arena.start(body.get("name", "")))
            elif path == "/api/abort":
                self._json(200, arena.abort(body.get("reason", "")))
            else:
                self._json(404, {"error": "not found"})

    return Handler


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8090)
    ap.add_argument("--collector", default="",
                    help="class leaderboard on the instructor's PC, e.g. http://192.168.0.10:8095")
    args = ap.parse_args()
    arena = Arena(args.collector)
    if arena.collector:
        if arena.check_collector():
            print(f"[track] class leaderboard: {arena.collector} (connected)")
        else:
            print(f"[track] warning: no class leaderboard answers at {arena.collector}\n"
                  f"        laps are kept on this laptop only. Check the address with the instructor.")
    threading.Thread(target=arena.follow, name="follow", daemon=True).start()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(arena))
    server.daemon_threads = True
    print(f"[track] http://127.0.0.1:{args.port}  (vECU pose from {ivn.API}/stream)  Ctrl-C to quit")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
