#!/usr/bin/env bash
# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      smoke_test.sh
# @brief     Prepare the lab environment and verify that it is ready
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)
#
# Prepares the lab environment and checks that it is ready. Run it once before the lab,
# after scripts/install_prereqs.sh.
#
#     ./scripts/smoke_test.sh              # prepare + verify (briefly starts the vECU)
#     ./scripts/smoke_test.sh --no-live    # skip the vECU start check (faster)
#
# Everything that costs network and time is finished here: fetching the submodule,
# pulling the vECU image, creating the Python environment. Nothing is downloaded during
# the lab itself.
#
# The vECU image comes from GHCR. If the network is slow, a tar handed out by the
# instructor also works. Search order:
#   $IMAGES_TAR  ->  ~/ioniq5*.tar(.gz)  ->  ioniq5*.tar(.gz) inside the repo

set -uo pipefail        # no -e. one failure must not stop the remaining checks

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV="${REPO_ROOT}/.venv"
COMPOSE_FILE="${REPO_ROOT}/vecu/docker/docker-compose.yml"
IMAGE="${VECU_IMAGE:-ghcr.io/cbnu-avlab/ioniq5-vecu:0.3.0}"
CHANNEL="vcan0"
HEALTH_URL="http://127.0.0.1:8088/api/health"
PY_MODULES="can, cantools, isotp, udsoncan"
RUN_LIVE=1
[ "${1:-}" = "--no-live" ] && RUN_LIVE=0

FAILED=0
ok()   { echo "  OK   $1"; }
bad()  { echo "  FAIL $1"; echo "         -> $2"; FAILED=$((FAILED + 1)); }
warn() { echo "  WARN $1"; echo "         -> $2"; }
work() { echo "  ...  $1"; }

echo "== IVN lab environment check =="
echo "   $(date '+%Y-%m-%d %H:%M')  user=${USER}  kernel=$(uname -r)"
echo

# ── 1. Where this runs ───────────────────────────────────────────────
if [ -f /.dockerenv ]; then
    bad "this was run inside a container" "run it from an Ubuntu (WSL) terminal"
elif grep -qsi microsoft /proc/sys/kernel/osrelease; then
    ok "WSL ($(. /etc/os-release && echo "$PRETTY_NAME"))"
else
    ok "Linux ($(. /etc/os-release && echo "$PRETTY_NAME")), not WSL"
fi

# ── 2. Submodule ─────────────────────────────────────────────────────
# If vecu/ is empty, every later step fails with symptoms that look unrelated.
if [ ! -f "${REPO_ROOT}/vecu/requirements.txt" ]; then
    work "vecu/ is empty. Fetching the submodule"
    git -C "$REPO_ROOT" submodule update --init --recursive >/dev/null 2>&1
fi
if [ -f "${REPO_ROOT}/vecu/requirements.txt" ]; then
    ok "vecu/ submodule ($(git -C "${REPO_ROOT}/vecu" describe --tags 2>/dev/null || echo unknown))"
else
    bad "could not fetch the vecu/ submodule" \
        "check your network and run git -C ${REPO_ROOT} submodule update --init --recursive"
fi

# ── 3. Script execute permissions ────────────────────────────────────
# Downloading as a zip or copying through Windows strips the permission bits.
chmod +x "${REPO_ROOT}"/scripts/*.sh "${REPO_ROOT}"/vecu/scripts/*.sh 2>/dev/null
ok "scripts/*.sh execute permission"

# ── 4. Packages ──────────────────────────────────────────────────────
MISSING_CMDS=""
for cmd in candump cansend cangen git python3; do
    command -v "$cmd" >/dev/null 2>&1 || MISSING_CMDS="${MISSING_CMDS} ${cmd}"
done
if [ -z "$MISSING_CMDS" ]; then
    ok "can-utils, git, python3"
else
    bad "missing commands:${MISSING_CMDS}" "./scripts/install_prereqs.sh"
fi

# ── 5. Docker ────────────────────────────────────────────────────────
DOCKER_OK=0
if ! command -v docker >/dev/null 2>&1; then
    bad "docker is missing" "./scripts/install_prereqs.sh"
elif ! docker compose version >/dev/null 2>&1; then
    bad "docker compose (v2) is missing" "./scripts/install_prereqs.sh"
elif ! docker info >/dev/null 2>&1; then
    if id -nG "$USER" | tr ' ' '\n' | grep -qx docker; then
        bad "the Docker daemon does not answer" \
            "sudo systemctl start docker   (if it keeps failing: wsl --shutdown in PowerShell and reopen)"
    else
        bad "no permission to use docker without sudo" \
            "./scripts/install_prereqs.sh, then wsl --shutdown in PowerShell and reopen Ubuntu"
    fi
else
    ok "docker $(docker version --format '{{.Server.Version}}' 2>/dev/null) + compose $(docker compose version --short 2>/dev/null)"
    DOCKER_OK=1
fi

# ── 6. vECU image ────────────────────────────────────────────────────
find_images_tar() {
    local candidate
    for candidate in "${IMAGES_TAR:-}" \
                     "$HOME"/ioniq5*.tar "$HOME"/ioniq5*.tar.gz \
                     "$REPO_ROOT"/ioniq5*.tar "$REPO_ROOT"/ioniq5*.tar.gz; do
        [ -n "$candidate" ] && [ -f "$candidate" ] && { echo "$candidate"; return 0; }
    done
    return 1
}

IMAGE_OK=0
if [ "$DOCKER_OK" -eq 1 ]; then
    if ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
        if TAR="$(find_images_tar)"; then
            work "loading the image from ${TAR}"
            docker load -i "$TAR" >/dev/null 2>&1
        else
            work "pulling ${IMAGE} (about 70MB)"
            docker pull -q "$IMAGE" >/dev/null 2>&1
        fi
    fi
    if docker image inspect "$IMAGE" >/dev/null 2>&1; then
        ok "image ${IMAGE}  (id $(docker image inspect "$IMAGE" --format '{{.Id}}' | cut -c8-19))"
        IMAGE_OK=1
    else
        bad "image ${IMAGE} is missing" \
            "check your network and run docker pull ${IMAGE}, or ask for the image tar"
    fi
fi

# ── 7. Python environment ────────────────────────────────────────────
# Mission scripts and self-checks run on the host, not in a container. Create the
# environment now so that nothing has to be downloaded during the lab.
if [ -x "${VENV}/bin/python" ] && "${VENV}/bin/python" -c "import ${PY_MODULES}" >/dev/null 2>&1; then
    ok ".venv (python-can, cantools, can-isotp, udsoncan)"
else
    work "creating .venv (downloads a few MB)"
    python3 -m venv "$VENV" >/dev/null 2>&1 && \
        "${VENV}/bin/pip" install -q -r "${REPO_ROOT}/requirements.txt" >/dev/null 2>&1
    if "${VENV}/bin/python" -c "import ${PY_MODULES}" >/dev/null 2>&1; then
        ok ".venv (python-can, cantools, can-isotp, udsoncan)"
    else
        bad "could not create .venv" \
            "sudo apt install python3-venv, then rm -rf .venv and run this again"
    fi
fi

# ── 8. Virtual CAN ───────────────────────────────────────────────────
# This is the step that used to need a custom kernel. Current WSL kernels ship vcan as a
# module, so an up-to-date WSL is all it takes. vcan0 disappears when WSL restarts.
VCAN_OK=0
if ! ip link show "$CHANNEL" 2>/dev/null | grep -qE "[<,]UP[,>]"; then
    work "bringing up ${CHANNEL} (asks for your password)"
    "${REPO_ROOT}/scripts/setup_vcan.sh" "$CHANNEL" >/dev/null 2>&1
fi
if ip link show "$CHANNEL" 2>/dev/null | grep -qE "[<,]UP[,>]"; then
    ok "${CHANNEL} is up (vcan module loaded)"
    VCAN_OK=1
elif ! modinfo vcan >/dev/null 2>&1; then
    bad "this kernel has no vcan module" \
        "in PowerShell: wsl --update, then wsl --shutdown, then open Ubuntu again"
else
    bad "could not bring up ${CHANNEL}" \
        "run ./scripts/setup_vcan.sh and read the error"
fi

# ── 9. vECU start check ──────────────────────────────────────────────
# Starts the vECU and the web tools for a few seconds and checks the whole chain:
# vECU -> vcan0 -> web tools. Containers that were already running are left alone.
bus_connected() {     # true when the web tools answer and receive vECU frames
    python3 - "$HEALTH_URL" >/dev/null 2>&1 <<'PY'
import json, sys, urllib.request
sys.exit(0 if json.load(urllib.request.urlopen(sys.argv[1], timeout=1)).get("connected") else 1)
PY
}

if [ "$RUN_LIVE" -eq 0 ]; then
    warn "vECU start check skipped (--no-live)" "run it once without --no-live before the lab"
elif [ "$DOCKER_OK" -eq 0 ] || [ "$IMAGE_OK" -eq 0 ] || [ "$VCAN_OK" -eq 0 ]; then
    bad "vECU start check not run" "fix the items above first"
else
    STARTED=0
    if [ -z "$(docker ps -q --filter name=^ioniq5-vecu$)" ]; then
        work "starting the vECU and web tools (up to 30 seconds)"
        if docker compose -f "$COMPOSE_FILE" up -d >/dev/null 2>&1; then
            STARTED=1
        else
            bad "the containers did not start" \
                "run ./scripts/run_vecu.sh and read the error (is port 8088 already in use?)"
        fi
    fi

    if [ "$STARTED" -eq 1 ] || [ -n "$(docker ps -q --filter name=^ioniq5-vecu$)" ]; then
        for _ in $(seq 30); do
            bus_connected && break
            sleep 1
        done
        FRAMES="$(timeout 3 candump -n 20 "$CHANNEL" 2>/dev/null | wc -l)"
        if [ "$FRAMES" -gt 0 ]; then
            ok "vECU sends frames on ${CHANNEL}"
        else
            bad "no frames on ${CHANNEL}" "run ./scripts/run_vecu.sh and read the vecu log"
        fi
        if bus_connected; then
            ok "web tools see the bus (${HEALTH_URL%/api/health})"
        else
            bad "web tools do not answer or do not see the bus" \
                "run ./scripts/run_vecu.sh and read the console log"
        fi
    fi

    # Only clean up what we started.
    [ "$STARTED" -eq 1 ] && docker compose -f "$COMPOSE_FILE" down >/dev/null 2>&1
fi

# ── Result ───────────────────────────────────────────────────────────
echo
if [ "$FAILED" -eq 0 ]; then
    cat <<'EOF'
All checks passed. The lab environment is ready.

  ./scripts/setup_vcan.sh     # vcan0 (after every WSL restart)
  ./scripts/run_vecu.sh       # vECU + web tools, then open http://localhost:8088
EOF
else
    echo "${FAILED} item(s) are not ready. Follow the '->' lines above."
    exit 1
fi
