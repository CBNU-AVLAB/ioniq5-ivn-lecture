<img src="docs/avlab_logo.png" alt="Autonomous Vehicle Laboratory (AVLAB)" width="130" align="right">

# ioniq5-ivn-lecture

<br clear="all">

Hands-on material for **in-vehicle networks (IVN)**: CAN, LIN, UDS diagnostics and
Automotive Ethernet (DoIP), built on a virtual ECU of the IONIQ5 test bench.

You listen to the bus, decode and send frames, diagnose a faulty ECU over UDS, and
finally drive a car around a track with nothing but CAN commands. Everything runs on a
laptop. No vehicle hardware is needed.

> This material was written as the hands-on part of an in-vehicle network course
> (HINT, 2nd cohort). It is written so that you can follow it from this document alone,
> even without attending the lectures.

> **Status:** setup and missions 1–8 are ready (draft).

---

## 1. Before the class: setup

Do this once before the class. It takes 30–60 minutes, most of it downloads.
Nothing is installed during the class itself.

**Done when:** `./scripts/smoke_test.sh` ends with `All checks passed.`

### What gets installed

| Where | What |
|---|---|
| Windows 11 | WSL2 with **Ubuntu 24.04**, VS Code + WSL extension |
| Ubuntu (WSL) | Docker Engine, can-utils, Python venv, this repo |
| Docker | the vECU image `ghcr.io/cbnu-avlab/ioniq5-vecu:0.3.0` (about 70MB) |

Docker Desktop for Windows is **not** used. Docker runs inside Ubuntu.

### Step 1. Check that virtualization is on

Open Task Manager → **Performance** → **CPU**. `Virtualization` must say **Enabled**.

If it says Disabled, turn on Intel VT-x (or AMD SVM) in the BIOS/UEFI settings.

### Step 2. Install WSL and Ubuntu 24.04

Open **PowerShell as administrator** and run:

```powershell
wsl --install -d Ubuntu-24.04
```

Reboot if it asks you to. Ubuntu then opens and asks for a new user name and password.
Remember the password: `sudo` asks for it.

Then bring WSL up to date. **This step matters:** current WSL kernels include the
virtual CAN (`vcan`) module this lab needs, older ones do not.

```powershell
wsl --update
wsl --shutdown
```

If WSL was already installed, run these two commands anyway.

### Step 3. Install VS Code (recommended)

Install [VS Code](https://code.visualstudio.com/) on Windows and add the **WSL**
extension (`ms-vscode-remote.remote-wsl`). Later, `code .` in Ubuntu opens the folder in
VS Code.

### Step 4. Get this repo

Open **Ubuntu** from the Start menu. All commands from here on run in Ubuntu.

```bash
cd ~
git clone --recursive https://github.com/CBNU-AVLAB/ioniq5-ivn-lecture.git
cd ioniq5-ivn-lecture
```

Keep the repo inside the Ubuntu home directory (`~`), not under `/mnt/c/`. Files on
the Windows drive are slow from WSL and lose their execute permission.

### Step 5. Install the packages

```bash
./scripts/install_prereqs.sh
```

It installs Docker Engine, Docker Compose v2, can-utils and python3-venv from the Ubuntu
archive, and lets you run `docker` without `sudo`.

If Docker Engine is already installed from Docker's own repository (`docker-ce`), the
script keeps it and installs only the rest. Do not remove it: `docker-ce` and Ubuntu's
`docker.io` cannot be installed together, and either one works for this lab.

That last change applies only after you log in again. When the script asks you to:

1. close every Ubuntu window,
2. run `wsl --shutdown` in PowerShell,
3. open Ubuntu again and `cd ~/ioniq5-ivn-lecture`.

### Step 6. Run the smoke test

```bash
./scripts/smoke_test.sh
```

It finishes everything that needs the network and then checks the environment:

| # | Check |
|---|---|
| 1 | running in WSL Ubuntu |
| 2 | `vecu/` submodule fetched |
| 3 | script execute permissions |
| 4 | `candump`, `cansend`, `git`, `python3` |
| 5 | Docker + Compose v2, usable without `sudo` |
| 6 | vECU image pulled (or loaded from a tar) |
| 7 | `.venv` with python-can, cantools, can-isotp, udsoncan |
| 8 | `vcan0` up (asks for your password) |
| 9 | vECU started for a few seconds: frames on `vcan0`, web tools see the bus |

Every line shows `OK` or `FAIL`. A `FAIL` line is followed by `->` and what to do.
Fix it and run the script again; it skips what is already done.

When the last line says `All checks passed.`, the laptop is ready for the class.

### Step 7. See it running (optional)

```bash
./scripts/run_vecu.sh
```

Open <http://localhost:8088> in a Windows browser. You should see the instrument cluster
and the bus monitor. `Ctrl-C` in the terminal stops everything.

---

## 2. On the day of the class

`vcan0` disappears every time WSL restarts. Bring it up again, then update the repo:

```bash
cd ~/ioniq5-ivn-lecture
./scripts/setup_vcan.sh
git pull
git submodule update --init --recursive
./scripts/smoke_test.sh
```

---

## 3. Missions

The lab runs as missions. Each one has a guide (Korean) and a Python file with one or two
functions to fill in. Start with [missions/README.md](missions/README.md).

| # | Mission | You fill in (required / optional) |
|---|---|---|
| 1 | [listen](missions/m1_listen.md): who talks on the bus, how often | `count_by_id()` / `period_ms()` |
| 2 | [decode](missions/m2_decode.md): bytes of 0x104 to degrees | `steer_deg()` / `brake_mm()` |
| 3 | [speak](missions/m3_speak.md): a cansend string that turns the wheel | `steer_frame()` / `brake_frame()` |
| 4 | [hack](missions/m4_hack.md): find the ID, replay, fault injection | `changing_ids()` / `max_gap_ms()` |
| 5 | [lin](missions/m5_lin.md): body domain, LIN protected ID | `lin_pid()` / `lin_checksum()` |
| 6 | [uds](missions/m6_uds.md): workshop scenario, security access, 0x2F | `security_key()` / `steer_request()` |
| 7 | [doip](missions/m7_doip.md): the same request over TCP 13400 | `doip_header()` / `diag_message()` |
| 8 | [driving challenge](missions/m8_drive.md): one lap of a figure-eight with CAN commands | `STEER_LOOP` / anything in `drive()` |

Each mission has a self-check that runs in three layers:

```bash
.venv/bin/python test/check_m3_speak.py            # offline: fixed inputs, known answers
.venv/bin/python test/check_m3_speak.py --frames   # the frames your code would send
.venv/bin/python test/check_m3_speak.py --live     # against the running vECU
```

The answers are in [solutions/](solutions/). `--file solutions/m3_speak.py` runs the same
check against the answer: if that passes and yours does not, the environment is fine.

### Driving with `lab/car.py`

```python
from lab import car
car.gear("D")
car.accel(30, for_s=2.0)                     # 30 % throttle, wait 2 s
car.steer(-90, for_s=1.5)                    # steering wheel 90 deg to the right
car.steer(0)
car.brake(60, until=lambda s: s.speed < 1)   # 60 mm brake stroke until stopped
```

`car.cruise(kmh)` holds a speed by adjusting the accelerator itself. Every call prints the
CAN frame it sent. A command holds until the next one; `for_s` and
`until` only decide how long to wait. accel() releases the brake and brake() releases the
accelerator. `car.release()` hands the car back to the keyboard.

### Driving challenge

```bash
./scripts/run_track.sh                             # track server, http://localhost:8090
.venv/bin/python missions/m8_drive.py --sim        # a lap in the simulator (seconds)
.venv/bin/python missions/m8_drive.py              # a judged lap on the vECU -> leaderboard
```

The track server reads the car's position from the vECU web tools, times the lap, counts
lane departures and keeps a leaderboard (`board.json`, per laptop). Ranking: fewer
departures first, then the shorter lap. The simulator (`lab/sim.py`) reuses the vECU's servo and vehicle models on
a virtual clock, so it predicts the real run closely but not exactly.

### Class leaderboard (optional)

The instructor can collect every student's laps on one screen. It needs the student
laptops and the instructor's PC on the same network, and a network that lets laptops talk
to each other (some classroom Wi-Fi blocks this). If it does not work, each laptop still
has its own leaderboard.

**Instructor's PC.** `lab/collector.py` is one file that needs only Python 3.8+. Find the
PC's address with `ipconfig` (IPv4 address of the Wi-Fi or Ethernet adapter), then either

- **Python on Windows** (simplest): install Python from python.org, copy `lab/collector.py`
  anywhere and run `py collector.py`. When Windows Firewall asks, allow access, including
  public networks if the classroom network is marked public.
- **Inside WSL**: `./scripts/run_collector.sh`. By default WSL is not reachable from other
  PCs. Switching WSL to mirrored networking (`networkingMode=mirrored` under `[wsl2]` in
  `%UserProfile%\.wslconfig`, then `wsl --shutdown`) and allowing TCP 8095 in the Hyper-V
  firewall is one way. Not tested in this course yet.

Open <http://localhost:8095> on the projector.

**Students.** Start the track server with the instructor's address. It says at once
whether the class leaderboard answers, and the track page shows whether each lap was sent.

```bash
./scripts/run_track.sh --collector http://<instructor IP>:8095
```

---

## 4. Common sticking points

| Symptom | What to do |
|---|---|
| `FAIL this kernel has no vcan module` | PowerShell: `wsl --update`, `wsl --shutdown`, reopen Ubuntu |
| `candump: vcan0: No such device` | `./scripts/setup_vcan.sh` (it disappears when WSL restarts) |
| `permission denied ... docker.sock` | You have not logged in again since Step 5. `wsl --shutdown` in PowerShell, reopen |
| `Cannot connect to the Docker daemon` | `sudo systemctl start docker` |
| `containerd.io : Conflicts: containerd` | Docker is already installed from Docker's repository. `git pull`, then run `./scripts/install_prereqs.sh` again |
| `docker` points to Docker Desktop | Turn off WSL integration for Ubuntu in Docker Desktop, or quit Docker Desktop |
| The image pull is very slow | Ask for the image tar, put it in `~`, run `./scripts/smoke_test.sh` again |
| `Permission denied` on `./scripts/*.sh` | `bash scripts/smoke_test.sh` (it restores the permissions) |
| `http://localhost:8088` does not open | Check that `./scripts/run_vecu.sh` is still running in Ubuntu |

---

## 5. Directory layout

```
ioniq5-ivn-lecture/
├─ vecu/               ioniq5-vecu submodule (virtual ECU + web tools, pinned to v0.3.0)
├─ lab/                ivn.py (bus, UDS, LIN helpers), car.py (driving API),
│                      track.py / arena.py / sim.py / challenge.py / web/ (driving challenge),
│                      collector.py (class leaderboard, standalone)
├─ missions/           mission guides (Korean) + the files you fill in
├─ solutions/          answers
├─ test/               self-checks (check_m*.py)
├─ scripts/
│  ├─ install_prereqs.sh   Docker, can-utils, python3-venv (once)
│  ├─ smoke_test.sh        prepare + verify (before the class)
│  ├─ setup_vcan.sh        bring up vcan0 (after every WSL restart)
│  ├─ run_vecu.sh          vECU + web tools on :8088
│  ├─ run_track.sh         driving challenge track server on :8090
│  └─ run_collector.sh     class leaderboard on the instructor's PC (:8095)
├─ docs/
└─ requirements.txt    host Python packages for .venv
```

---

## 6. License

Two licenses, split by what the file is. **Neither permits commercial use.**

| What | License | Covers |
|---|---|---|
| Lecture material | [CC BY-NC-SA 4.0](LICENSE) | `README.md`, `docs/`, `missions/*.md` |
| Code | [PolyForm Noncommercial 1.0.0](LICENSE-CODE) | `lab/`, `missions/*.py`, `solutions/`, `test/`, `scripts/`, `docker/` |

Both let you use, modify and redistribute for any noncommercial purpose with
attribution. The split exists because Creative Commons licenses are not written for
software, so the code carries a license built for it. PolyForm Noncommercial explicitly
permits use by educational and public research institutions.

`vecu/` is a submodule ([CBNU-AVLAB/ioniq5-vecu](https://github.com/CBNU-AVLAB/ioniq5-vecu))
and carries its own terms. Neither license above applies to it.

---

## 7. Maintainer

Junhyeok Seo — jun2342@chungbuk.ac.kr
Autonomous Vehicle Laboratory (AVLAB), Chungbuk National University
