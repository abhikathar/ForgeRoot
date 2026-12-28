#!/usr/bin/env bash
#
# ForgeRoot setup.sh
# Deploys the full ForgeRoot challenge machine on a clean Ubuntu 24.04
# install. Idempotent: safe to re-run (use reset.sh for a true
# challenge-state reset instead).
#
# Usage: sudo ./setup.sh
#
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
    echo "setup.sh must be run as root (sudo ./setup.sh)" >&2
    exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BUILDUSER_PASSWORD="ForgeBuild2026!"   # starting, documented low-priv credential

echo "[*] 1/9  Installing OS packages"
apt-get update -qq
apt-get install -y -qq python3 python3-venv python3-pip gcc libcap2-bin acl >/dev/null

echo "[*] 2/9  Creating groups and users"
groupadd -f devs
getent group forge   >/dev/null || groupadd forge

id -u forge     >/dev/null 2>&1 || useradd  --system --no-create-home --shell /usr/sbin/nologin -g forge forge
id -u builduser >/dev/null 2>&1 || useradd  --create-home --shell /bin/bash -G devs builduser
echo "builduser:${BUILDUSER_PASSWORD}" | chpasswd
usermod -aG devs builduser

echo "[*] 3/9  Creating directory layout"
install -d -o forge -g devs -m 0750 /opt/forge
install -d -o forge -g devs  -m 0750 /opt/forge/forge_plugins
install -d -o forge -g forge -m 0750 /var/lib/forge
install -d -o forge -g forge -m 0750 /var/lib/forge/staging
install -d -o forge -g forge -m 0750 /var/lib/forge/artifacts
install -d -o forge -g forge -m 0750 /var/lib/forge/restore
install -d -o forge -g forge -m 0750 /var/lib/forge/restore-queue
install -d -o root  -g forge -m 0750 /etc/forge
install -d -o root  -g root  -m 0755 /var/log/forge

echo "[*] 4/9  Deploying application source"
cp "${SCRIPT_DIR}/service/forge-service.py" /opt/forge/forge-service.py
cp "${SCRIPT_DIR}/service/jwt_util.py"       /opt/forge/jwt_util.py
cp "${SCRIPT_DIR}/service/forge_plugins/__init__.py"   /opt/forge/forge_plugins/__init__.py
cp "${SCRIPT_DIR}/service/forge_plugins/pep8check.py"  /opt/forge/forge_plugins/pep8check.py
chown -R forge:devs /opt/forge/forge-service.py /opt/forge/jwt_util.py /opt/forge/forge_plugins
chmod -R u+rwX,g+rX,o-rwx /opt/forge/forge-service.py /opt/forge/jwt_util.py /opt/forge/forge_plugins
# ^ forge-service.py and forge_plugins are group-readable by `devs` so
#   builduser can read application source to debug CI job failures --
#   this is an intentional, documented business reason for the access,
#   not an oversight.

echo "[*] 5/9  Python virtualenv + dependencies"
python3 -m venv /opt/forge/venv
/opt/forge/venv/bin/pip install -q --upgrade pip
/opt/forge/venv/bin/pip install -q -r "${SCRIPT_DIR}/requirements.txt"
chown -R forge:forge /opt/forge/venv

echo "[*] 6/9  Generating secrets and application users"
APP_SECRET="$(head -c32 /dev/urandom | sha256sum | cut -d' ' -f1)"
cat > /etc/forge/service.env <<EOF
APP_SECRET=${APP_SECRET}
EOF
chown root:forge /etc/forge/service.env
chmod 0640 /etc/forge/service.env

cat > /etc/forge/users.json <<EOF
{
  "builduser": {"password": "${BUILDUSER_PASSWORD}", "role": "user"}
}
EOF
chown root:forge /etc/forge/users.json
chmod 0640 /etc/forge/users.json

echo "[*] 7/9  Building and installing forge-admin"
gcc -O2 -Wall -o /usr/local/bin/forge-admin "${SCRIPT_DIR}/binaries/forge-admin.c"
chown root:root /usr/local/bin/forge-admin
chmod 0755 /usr/local/bin/forge-admin
setcap cap_dac_override+ep /usr/local/bin/forge-admin

install -m 0755 "${SCRIPT_DIR}/binaries/forge-orchestrator.py" /usr/local/sbin/forge-orchestrator.py
cp "${SCRIPT_DIR}/pipeline.conf.default" /etc/forge/pipeline.conf
chown root:root /etc/forge/pipeline.conf
chmod 0644 /etc/forge/pipeline.conf

echo "[*] 8/9  Installing systemd units"
cp "${SCRIPT_DIR}/systemd/"*.service "${SCRIPT_DIR}/systemd/"*.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now forge-service.service
systemctl enable --now forge-admin-queue.timer
systemctl enable --now forge-orchestrator.timer

echo "[*] 9/9  Placing final objective flag"
install -d -o root -g root -m 0700 /root
FLAG="FORGEROOT{$(head -c16 /dev/urandom | md5sum | cut -d' ' -f1)}"
echo "${FLAG}" > /root/forge-root.txt
chown root:root /root/forge-root.txt
chmod 0600 /root/forge-root.txt

echo
echo "[+] ForgeRoot deployed."
echo "[+] Starting credential: builduser / ${BUILDUSER_PASSWORD} (SSH, port 22)"
echo "[+] Service listening on: 0.0.0.0:8080"
echo "[+] Run ./healthcheck.sh to verify the deployment."
