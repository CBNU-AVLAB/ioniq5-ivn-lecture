# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      _check.py
# @brief     Shared parts of the mission self-checks (report, loading, options)
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)

"""
Shared parts of test/check_m*.py.

Every check runs in up to three layers, from cheap to convincing:

  offline   your function against fixed inputs with known answers. Needs only Python
  --frames  the frames your code would put on the bus, printed as candump shows them
  --live    against the running vECU (./scripts/run_vecu.sh must be up)

`--file <path>` checks another file instead of missions/<mission>.py. Point it at
solutions/ when you cannot tell whether the problem is your code or the environment.
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
import traceback
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


class Report:
    """Prints like smoke_test.sh and counts the failures."""

    def __init__(self) -> None:
        self.failed = 0

    @staticmethod
    def section(title: str) -> None:
        print(f"\n[{title}]")

    @staticmethod
    def ok(msg: str) -> None:
        print(f"  OK   {msg}")

    def bad(self, msg: str, hint: str) -> None:
        self.failed += 1
        print(f"  FAIL {msg}")
        print(f"         -> {hint}")

    @staticmethod
    def warn(msg: str, hint: str) -> None:
        print(f"  WARN {msg}")
        print(f"         -> {hint}")

    @staticmethod
    def info(msg: str) -> None:
        print(f"       {msg}")

    def check(self, cond: bool, msg: str, hint: str) -> bool:
        if cond:
            self.ok(msg)
        else:
            self.bad(msg, hint)
        return bool(cond)

    def call(self, fn, *args, hint: str = "함수 안에서 예외가 났다. 위 트레이스의 마지막 줄을 봐라"):
        """Call a student function. On an exception, report it and return None."""
        try:
            return fn(*args)
        except NotImplementedError:
            self.bad(f"{fn.__name__}() 가 아직 비어 있다 (NotImplementedError)",
                     "TODO 부분을 채워라")
        except Exception as exc:                          # noqa: BLE001 - report, do not hide
            tb = traceback.extract_tb(exc.__traceback__)[-1]
            self.bad(f"{fn.__name__}{args} 에서 예외 - {type(exc).__name__}: {exc}",
                     f"{Path(tb.filename).name}:{tb.lineno} 줄을 다시 봐라. {hint}")
        return None

    def finish(self) -> None:
        print()
        if self.failed == 0:
            print("모두 통과했다.")
            sys.exit(0)
        print(f"{self.failed}개 항목이 실패했다. '->' 줄을 따라가라.")
        sys.exit(1)


def options(mission: str, doc: str):
    """Parse the common options. Returns (args, path of the file under test)."""
    ap = argparse.ArgumentParser(description=doc)
    ap.add_argument("--file", type=Path, default=REPO_ROOT / "missions" / f"{mission}.py",
                    help="file to check (default: missions/%(default)s)")
    ap.add_argument("--frames", action="store_true",
                    help="print the frames your code would send, as candump shows them")
    ap.add_argument("--live", action="store_true",
                    help="also check against the running vECU (./scripts/run_vecu.sh)")
    args = ap.parse_args()
    return args, args.file.resolve()


def load(path: Path, *names: str):
    """Import the file under test straight from its path and check the functions exist."""
    if not path.is_file():
        print(f"Error: {path} 가 없다.")
        sys.exit(2)
    if str(path.parent) not in sys.path:
        sys.path.insert(0, str(path.parent))             # so its `import _path` works
    spec = importlib.util.spec_from_file_location(f"student_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception as exc:                              # noqa: BLE001
        print(f"Error: {path.name} 를 불러오다 예외가 났다 - {type(exc).__name__}: {exc}")
        sys.exit(2)
    for name in names:
        if not callable(getattr(module, name, None)):
            print(f"Error: {path.name} 에 {name}() 가 없다. 함수 이름을 바꾸지 마라.")
            sys.exit(2)
    print(f"검사 대상: {path.relative_to(REPO_ROOT) if path.is_relative_to(REPO_ROOT) else path}")
    return module


def live_ready(rep: Report) -> bool:
    """True if vcan0 and the web tools answer. Reports what is missing otherwise."""
    import json
    import urllib.request
    try:
        with urllib.request.urlopen("http://127.0.0.1:8088/api/health", timeout=2) as r:
            health = json.loads(r.read())
    except OSError:
        rep.bad("vECU 웹 도구가 응답하지 않는다", "다른 터미널에서 ./scripts/run_vecu.sh 를 실행해 둬라")
        return False
    if not health.get("connected"):
        rep.bad("웹 도구가 ECU 프레임을 받지 못한다",
                "vcan0 확인(./scripts/setup_vcan.sh) 후 ./scripts/run_vecu.sh 를 다시 실행")
        return False
    return True
