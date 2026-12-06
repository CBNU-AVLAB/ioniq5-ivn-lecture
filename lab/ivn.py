# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      ivn.py
# @brief     Bus helpers for the missions: listen, send, UDS, LIN, faults
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)

"""
Small helpers so that a mission script stays 5~15 lines.

    from lab import ivn
    frames = ivn.listen(1.0)                    # 1 s of vcan0, decoded with the dbc
    ivn.send_raw("101#18150000")                # same as: cansend vcan0 101#18150000
    ivn.send("ADA_S_101", target_pos=90)        # by name, the dbc packs the bits
    r = ivn.uds("ADA_S", "22 F1 90")            # one UDS request through the web tester
    lin = ivn.listen_lin(1.0)                   # LIN frames (not on vcan0)

CAN goes straight to vcan0 (python-can + the vecu dbc). UDS, LIN, gear and fault injection
go through the web tool API on http://127.0.0.1:8088, so `./scripts/run_vecu.sh` has to be
running.
"""

from __future__ import annotations

import atexit
import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Iterable, List, Optional

import lab  # noqa: F401  (puts vecu/src on sys.path)

CHANNEL = "vcan0"
API = "http://127.0.0.1:8088"


# ── frames ────────────────────────────────────────────────────────────
@dataclass
class Frame:
    """One CAN frame as the missions see it."""

    t: float                 # receive time, epoch seconds
    id: int                  # CAN ID
    data: bytes
    name: Optional[str] = None                     # dbc message name, None if not in the dbc
    signals: dict = field(default_factory=dict)    # dbc decode, {} if not in the dbc

    def candump(self) -> str:
        """The line candump prints for this frame."""
        return candump_line(self.id, self.data)

    def __repr__(self) -> str:
        return f"Frame({self.candump().strip()}  {self.name or ''})"


def candump_line(can_id: int, data: bytes, channel: str = CHANNEL) -> str:
    return f"  {channel}  {can_id:03X}   [{len(data)}]  {' '.join(f'{b:02X}' for b in data)}"


def cansend_string(can_id: int, data: bytes) -> str:
    """'101#18150000' — the argument cansend takes."""
    return f"{can_id:03X}#{bytes(data).hex().upper()}"


def parse_cansend(text: str):
    """'101#18150000' -> (0x101, b'\\x18\\x15\\x00\\x00')."""
    can_id, _, data = text.strip().partition("#")
    if not _:
        raise ValueError(f"not in cansend format (ID#DATA): {text!r}")
    return int(can_id, 16), bytes.fromhex(data.replace(".", ""))


_bus = None


@atexit.register
def _close_bus() -> None:
    """Shut the socket down before interpreter teardown (python-can warns otherwise).
    Registered at import, so it runs after car.py's own exit handler."""
    global _bus
    if _bus is not None:
        _bus.close()
        _bus = None


def bus():
    """The shared vcan0 connection (ioniq5_vecu.bus.CanBus), opened on first use."""
    global _bus
    if _bus is None:
        from ioniq5_vecu.bus import CanBus
        try:
            _bus = CanBus(channel=CHANNEL)
        except OSError as exc:
            raise SystemExit(f"Error: cannot open {CHANNEL} ({exc})\n"
                             f"    -> ./scripts/setup_vcan.sh") from None
    return _bus


def _to_frame(msg) -> Frame:
    decoded = bus().decode(msg)
    name, signals = (decoded[0], decoded[1]) if decoded else (None, {})
    return Frame(msg.timestamp, msg.arbitration_id, bytes(msg.data), name, signals)


def listen(seconds: float = 1.0, ids: Optional[Iterable[int]] = None) -> List[Frame]:
    """Every frame seen on vcan0 for `seconds`. `ids` keeps only those CAN IDs."""
    keep = set(ids) if ids is not None else None
    b = bus().bus
    while b.recv(0) is not None:       # drop what queued up before the call
        pass
    frames: List[Frame] = []
    end = time.monotonic() + seconds
    while (rest := end - time.monotonic()) > 0:
        msg = b.recv(rest)
        if msg is None:
            break
        if keep is None or msg.arbitration_id in keep:
            frames.append(_to_frame(msg))
    return frames


def send_raw(text: str) -> Frame:
    """Send a frame given in cansend format, e.g. '101#18150000'."""
    import can
    can_id, data = parse_cansend(text)
    bus().send_frame(can.Message(arbitration_id=can_id, data=data, is_extended_id=False))
    return Frame(time.time(), can_id, data)


def send(name: str, **signals) -> Frame:
    """Send a dbc message by name. Signals not given get their dbc default."""
    msg = bus().send(name, signals, fill_defaults=True)
    return _to_frame(msg)


# ── web tool API ──────────────────────────────────────────────────────
def _api(path: str, body: Optional[dict] = None, timeout: float = 20.0) -> dict:
    req = urllib.request.Request(API + path)
    if body is not None:
        req.data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")
        raise RuntimeError(f"{path}: HTTP {exc.code} {detail}") from None
    except urllib.error.URLError:
        raise SystemExit(f"Error: the vECU web tools do not answer on {API}\n"
                         f"    -> start them in another terminal: ./scripts/run_vecu.sh") from None


def api_get(path: str) -> dict:
    return _api(path)


def api_post(path: str, body: dict) -> dict:
    return _api(path, body)


def stream(path: str):
    """Yield the JSON of each SSE `data:` line of a web tool stream."""
    try:
        r = urllib.request.urlopen(API + path, timeout=5)
    except urllib.error.URLError:
        raise SystemExit(f"Error: the vECU web tools do not answer on {API}\n"
                         f"    -> start them in another terminal: ./scripts/run_vecu.sh") from None
    with r:
        for line in r:
            if line.startswith(b"data: "):
                yield json.loads(line[6:])


@dataclass
class UdsResult:
    """One UDS request and its answer, as the web tester reports it."""

    request: bytes
    status: str                    # positive / negative / suppressed / timeout
    response: Optional[bytes]      # final response, None if suppressed or timed out
    raw: dict                      # the whole /api/uds/request answer

    @property
    def ok(self) -> bool:
        return self.status == "positive"

    @property
    def nrc(self) -> Optional[int]:
        """Negative response code (the 3rd byte of 7F xx NN), else None."""
        if self.response and self.response[0] == 0x7F and len(self.response) >= 3:
            return self.response[2]
        return None

    def __repr__(self) -> str:
        resp = self.response.hex(" ").upper() if self.response else "-"
        return f"UDS {self.request.hex(' ').upper()} -> {resp}  ({self.status})"


def uds(node: str, request, transport: str = "can") -> UdsResult:
    """One UDS request to ADA_S / ADA_B / ADE_A. `request` is bytes or hex text ('22 F1 90').

    The web tool server does the ISO-TP (CAN) or DoIP (transport='doip') part, so the
    exchange also shows up on the tester page and in candump."""
    if isinstance(request, (bytes, bytearray)):
        request = bytes(request).hex()
    d = api_post("/api/uds/request", {"node": node, "data": request, "transport": transport})
    resp = bytes.fromhex(d["response"]) if d.get("response") else None
    return UdsResult(bytes.fromhex(d["request"]), d["status"], resp, d)


@dataclass
class LinFrame:
    """One LIN slot. data/checksum are None if the publisher did not answer."""

    t: float
    id: int
    pid: int
    publisher: str
    data: Optional[bytes]
    checksum: Optional[int]
    name: Optional[str]
    signals: Optional[dict]


def listen_lin(seconds: float = 1.0) -> List[LinFrame]:
    """LIN frames for `seconds`. LIN is not on vcan0, so this reads the web tool stream."""
    out: List[LinFrame] = []
    end = time.monotonic() + seconds
    for batch in stream("/api/lin"):
        for f in batch["frames"]:
            out.append(LinFrame(f["t"], f["id"], f["pid"], f["publisher"],
                                bytes.fromhex(f["data"]) if f["data"] is not None else None,
                                f["checksum"], f.get("name"), f.get("signals")))
        if time.monotonic() >= end:
            break
    return out


def body_switch(switch: str, value: int) -> dict:
    """Operate a body switch: LEFT / RIGHT / HAZARD / HEADLAMP (0/1), WIPER (0/1/2)."""
    return api_post("/api/body/switch", {"switch": switch, "value": value})


def power(node: str, on: bool) -> None:
    """Cut (on=False) or restore (on=True) an ECU's power: ADA_S ADA_B ADE_A BCM SWM LAMP."""
    api_post("/api/fault", {"node": node, "fault": "power", "active": not on})
