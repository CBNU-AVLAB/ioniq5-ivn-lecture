#!/usr/bin/env bash
# @copyright Chungbuk National University, Autonomous Vehicle Laboratory, 2026.
#            Licensed under the PolyForm Noncommercial License 1.0.0. See LICENSE-CODE.
#            SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
#
# @file      install_prereqs.sh
# @brief     Install Docker Engine, can-utils and python3-venv inside WSL Ubuntu
#
# @date      2026-12-05 created by Junhyeok Seo (jun2342@chungbuk.ac.kr)
#
# Installs everything the lab needs from the Ubuntu archive. Run it once, inside WSL.
# If Docker Engine is already installed from Docker's own repository (docker-ce), that
# Docker is kept: docker-ce and Ubuntu's docker.io cannot be installed together.
#
#     ./scripts/install_prereqs.sh
#
# Docker Engine runs inside WSL. Docker Desktop for Windows is not needed (and not used).
# After this script, close every Ubuntu window and run `wsl --shutdown` in PowerShell
# once, so that the new docker group membership takes effect.

set -euo pipefail

PACKAGES=(can-utils python3-venv git)

if [ -f /.dockerenv ]; then
    echo "Error: this was run inside a container. Run it from an Ubuntu (WSL) terminal."
    exit 1
fi

if ! grep -qs 'VERSION_ID="24.04"' /etc/os-release; then
    echo "Warning: this lab was tested on Ubuntu 24.04. Continuing anyway."
fi

# docker-ce (download.docker.com) needs containerd.io, which conflicts with the containerd
# that docker.io needs, so apt refuses to install docker.io next to it. Keep whichever is there.
if dpkg -s docker-ce >/dev/null 2>&1; then
    echo "Docker Engine from Docker's repository (docker-ce) is installed. Keeping it."
    if ! dpkg -s docker-compose-plugin >/dev/null 2>&1; then
        PACKAGES+=(docker-compose-plugin)
    fi
elif dpkg -s docker.io >/dev/null 2>&1; then
    echo "Docker Engine from the Ubuntu archive (docker.io) is installed. Keeping it."
    PACKAGES+=(docker-compose-v2)
else
    PACKAGES=(docker.io docker-compose-v2 "${PACKAGES[@]}")
fi

echo "== Installing: ${PACKAGES[*]} =="
sudo apt-get update
sudo apt-get install -y "${PACKAGES[@]}"

# Docker starts as a systemd service. Ubuntu 24.04 on WSL has systemd on by default.
if [ "$(ps -p 1 -o comm= 2>/dev/null)" = "systemd" ]; then
    sudo systemctl enable --now docker >/dev/null
else
    echo
    echo "Warning: systemd is not running, so Docker will not start by itself."
    echo "    -> add the two lines below to /etc/wsl.conf, then run 'wsl --shutdown' in PowerShell"
    echo "       [boot]"
    echo "       systemd=true"
fi

# Lets you run docker without sudo. Applies from the next login.
NEED_RELOGIN=0
if ! id -nG "$USER" | tr ' ' '\n' | grep -qx docker; then
    sudo usermod -aG docker "$USER"
    NEED_RELOGIN=1
fi

echo
echo "Done."
if [ "$NEED_RELOGIN" -eq 1 ]; then
    cat <<'MSG'
You were added to the docker group. To apply it:
  1) close every Ubuntu window
  2) in PowerShell:  wsl --shutdown
  3) open Ubuntu again and run  ./scripts/smoke_test.sh
MSG
else
    echo "Next: ./scripts/smoke_test.sh"
fi
