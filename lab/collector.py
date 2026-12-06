#!/usr/bin/env python3
# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      collector.py
# @brief     Class leaderboard for the driving challenge, run on the instructor's PC
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)

"""
Class leaderboard. Runs on the instructor's PC and collects the laps that the students'
track servers (lab/arena.py) send to it.

    python3 collector.py                  # WSL / Linux / macOS
    py collector.py                       # Windows (python.org Python)
    -> show http://localhost:8095 on the projector

Students start their track server with the instructor's address:

    ./scripts/run_track.sh --collector http://<instructor IP>:8095

Standard library only and imports nothing from this repo, so this one file can be copied
to any PC with Python 3.8+ and run there.

  GET  /              class leaderboard page (refreshes itself)
  GET  /api/board     best lap per name: fewer departures first, then the shorter lap
  GET  /api/ping      for the students' connection check
  POST /api/submit    one lap from a student's track server

Anyone on the network can post to /api/submit. That is accepted for a classroom.
"""

import argparse
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BOARD_FILE = "class_board.json"          # in the current directory
MAX_BODY = 2048

PAGE = """<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><title>반 전체 기록판</title>
<style>
 body{margin:0;font-family:"Segoe UI","Malgun Gothic",sans-serif;background:#f3f4f7;color:#1d2433}
 header{background:#13276F;color:#fff;padding:14px 24px;display:flex;align-items:baseline;gap:16px}
 header h1{margin:0;font-size:26px} header span{opacity:.8}
 #info{margin-left:auto;font-size:14px}
 table{width:calc(100% - 48px);margin:20px 24px;border-collapse:collapse;font-size:24px;
       font-variant-numeric:tabular-nums;background:#fff}
 th,td{padding:10px 14px;border-bottom:1px solid #eceef2;text-align:right}
 th:nth-child(2),td:nth-child(2){text-align:left} th{color:#5b6475;font-size:16px}
 tr.top td{font-weight:700} tr.dnf td{color:#9aa1ad} tr.new td{background:#fff6d6}
</style></head><body>
<header><h1>CAN 드라이빙 챌린지</h1><span>반 전체 기록판 · 이탈이 적은 순, 같으면 빠른 순</span>
<span id="info"></span></header>
<table><thead><tr><th>#</th><th>이름</th><th>이탈</th><th>랩 타임</th><th>시도</th><th>시각</th></tr></thead>
<tbody id="board"></tbody></table>
<script>
const esc=(s)=>String(s).replace(/[&<>"]/g,(c)=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
let latest=0;
async function load(){
  try{
    const d=await (await fetch("/api/board")).json();
    const newest=Math.max(0,...d.rows.map((r)=>r.received));
    document.getElementById("board").innerHTML=d.rows.map((r,i)=>{
      const cls=(r.finished?(i<3?"top":""):"dnf")+(r.received===newest&&newest>latest&&latest?" new":"");
      return r.finished
        ?`<tr class="${cls}"><td>${i+1}</td><td>${esc(r.name)}</td><td>${r.departures}</td><td>${r.time_s.toFixed(2)}</td><td>${r.tries}</td><td>${esc(r.at)}</td></tr>`
        :`<tr class="${cls}"><td>-</td><td>${esc(r.name)}</td><td colspan="2">${esc(r.reason)}</td><td>${r.tries}</td><td>${esc(r.at)}</td></tr>`;
    }).join("");
    document.getElementById("info").textContent=`참가 ${d.rows.length}명 · 기록 ${d.total}개`;
    latest=Math.max(latest,newest);
  }catch(e){document.getElementById("info").textContent="서버 연결 끊김";}
}
load(); setInterval(load,2000);
</script></body></html>"""


def rank_key(r):
    """Finished first, then fewer departures, then a shorter lap (same rule as lab/track.py)."""
    return (0, r["departures"], r["time_s"]) if r["finished"] else (1, 0, -r["time_s"])


def clean(body):
    """Validate one submitted lap. Returns the stored record or raises ValueError."""
    name = str(body.get("name", "")).strip()[:24]
    if not name:
        raise ValueError("name is required")
    finished = bool(body.get("finished"))
    time_s = float(body.get("time_s"))
    departures = int(body.get("departures"))
    if not (0 <= time_s <= 600 and 0 <= departures <= 999):
        raise ValueError("time_s or departures out of range")
    return {"name": name, "finished": finished, "time_s": round(time_s, 2),
            "departures": departures, "reason": str(body.get("reason", ""))[:60],
            "host": str(body.get("host", ""))[:40],
            "at": time.strftime("%H:%M:%S"), "received": time.time()}


class Board:
    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        try:
            with open(path, encoding="utf-8") as f:
                self.runs = json.load(f)
        except (OSError, ValueError):
            self.runs = []

    def add(self, record):
        with self.lock:
            self.runs.append(record)
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.runs, f, ensure_ascii=False, indent=1)

    def best(self):
        with self.lock:
            runs = list(self.runs)
        best, tries = {}, {}
        for r in runs:
            tries[r["name"]] = tries.get(r["name"], 0) + 1
            if r["name"] not in best or rank_key(r) < rank_key(best[r["name"]]):
                best[r["name"]] = r
        rows = sorted(best.values(), key=rank_key)
        return {"rows": [dict(r, tries=tries[r["name"]]) for r in rows], "total": len(runs)}


def make_handler(board):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, code, body, ctype="application/json; charset=utf-8"):
            data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path = self.path.split("?", 1)[0]
            if path == "/":
                self._send(200, PAGE.encode(), "text/html; charset=utf-8")
            elif path == "/api/board":
                self._send(200, board.best())
            elif path == "/api/ping":
                self._send(200, {"ok": True, "service": "ivn-class-board"})
            else:
                self._send(404, {"error": "not found"})

        def do_POST(self):
            if self.path.split("?", 1)[0] != "/api/submit":
                self._send(404, {"error": "not found"})
                return
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                self._send(413, {"error": "body too large"})
                return
            try:
                record = clean(json.loads(self.rfile.read(length) or b"{}"))
            except (ValueError, TypeError) as exc:
                self._send(400, {"error": str(exc)})
                return
            board.add(record)
            state = "완주" if record["finished"] else "실패"
            print(f"[{record['at']}] {record['name']:<24} {state} 이탈 {record['departures']} "
                  f"{record['time_s']:.2f}s  ({self.client_address[0]})")
            self._send(200, {"ok": True})

    return Handler


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8095)
    ap.add_argument("--host", default="0.0.0.0", help="address to listen on (default: all)")
    ap.add_argument("--file", default=BOARD_FILE, help="where the laps are kept")
    args = ap.parse_args()
    board = Board(os.path.abspath(args.file))
    server = ThreadingHTTPServer((args.host, args.port), make_handler(board))
    server.daemon_threads = True
    print(f"[collector] http://localhost:{args.port}  (laps: {board.path}, {len(board.runs)} so far)")
    print(f"[collector] students: ./scripts/run_track.sh --collector http://<this PC's IP>:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
