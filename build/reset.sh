#!/usr/bin/env bash
#
# ForgeRoot reset.sh
# Restores the challenge to its initial state after a solve, without
# re-running the full install. Safe to run repeatedly.
#
# Usage: sudo ./reset.sh
#
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
    echo "reset.sh must be run as root (sudo ./reset.sh)" >&2
    exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "[*] Stopping services"
systemctl stop forge-service.service || true
systemctl stop forge-admin-queue.timer || true
systemctl stop forge-orchestrator.timer || true

echo "[*] Removing previous privilege-escalation artifacts"
rm -f /tmp/rootbash

echo "[*] Clearing job/queue state"
rm -rf /var/lib/forge/staging/*
rm -rf /var/lib/forge/artifacts/*
rm -rf /var/lib/forge/restore/*
rm -rf /var/lib/forge/restore-queue/*

echo "[*] Restoring application source and plugins"
cp "${SCRIPT_DIR}/service/forge-service.py" /opt/forge/forge-service.py
cp "${SCRIPT_DIR}/service/jwt_util.py" /opt/forge/jwt_util.py
cp "${SCRIPT_DIR}/service/forge_plugins/__init__.py" /opt/forge/forge_plugins/__init__.py
cp "${SCRIPT_DIR}/service/forge_plugins/pep8check.py" /opt/forge/forge_plugins/pep8check.py

find /opt/forge/forge_plugins -maxdepth 1 -type f -name '*.py' \
    ! -name '__init__.py' ! -name 'pep8check.py' -delete

chown forge:devs /opt/forge/forge-service.py /opt/forge/jwt_util.py
chown -R forge:devs /opt/forge/forge_plugins
chmod 0750 /opt/forge
chmod 0640 /opt/forge/forge-service.py /opt/forge/jwt_util.py
chmod -R u+rwX,g+rX,o-rwx /opt/forge/forge_plugins

echo "[*] Restoring default pipeline configuration (clearing any post_hook)"
cp "${SCRIPT_DIR}/pipeline.conf.default" /etc/forge/pipeline.conf
chown root:root /etc/forge/pipeline.conf
chmod 0644 /etc/forge/pipeline.conf

echo "[*] Regenerating the final objective flag"
FLAG="FORGEROOT{$(head -c16 /dev/urandom | md5sum | cut -d' ' -f1)}"
echo "${FLAG}" > /root/forge-root.txt
chown root:root /root/forge-root.txt
chmod 0600 /root/forge-root.txt

echo "[*] Restarting services"
systemctl start forge-service.service
systemctl start forge-admin-queue.timer
systemctl start forge-orchestrator.timer

echo "[+] ForgeRoot reset to initial state."
