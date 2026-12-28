#!/usr/bin/env bash
#
# ForgeRoot healthcheck.sh
# Verifies the machine is deployed correctly and the intended attack
# surface is present. Does not solve the challenge.
#
set -uo pipefail

PASS=0
FAIL=0

check() {
    local desc="$1"
    local result="$2"
    if [[ "$result" -eq 0 ]]; then
        printf "[+] %-45s OK\n" "$desc"
        PASS=$((PASS + 1))
    else
        printf "[-] %-45s FAIL\n" "$desc"
        FAIL=$((FAIL + 1))
    fi
}

id builduser >/dev/null 2>&1
check "builduser exists" $?

getent group devs >/dev/null 2>&1
check "devs group exists" $?

groups builduser 2>/dev/null | grep -qw devs
check "builduser is in devs group" $?

id forge >/dev/null 2>&1
check "forge service account exists" $?

systemctl is-active --quiet forge-service.service
check "forge-service.service active" $?

systemctl is-active --quiet forge-admin-queue.timer
check "forge-admin-queue.timer active" $?

systemctl is-active --quiet forge-orchestrator.timer
check "forge-orchestrator.timer active" $?

curl -fsS --max-time 5 http://127.0.0.1:8080/api/health >/dev/null 2>&1
check "forge-service HTTP health endpoint responds" $?

getcap /usr/local/bin/forge-admin 2>/dev/null | grep -q cap_dac_override
check "forge-admin has cap_dac_override capability" $?

[[ -r /etc/forge/service.env ]] || [[ -f /etc/forge/service.env ]]
check "service.env present" $?

[[ -f /root/forge-root.txt ]]
check "final objective flag present" $?

[[ "$(stat -c %a /root/forge-root.txt 2>/dev/null)" == "600" ]]
check "final objective flag permissions (0600)" $?

echo
echo "Summary: ${PASS} passed, ${FAIL} failed"
[[ "$FAIL" -eq 0 ]] && echo "[+] HEALTH CHECK: PASS" || { echo "[-] HEALTH CHECK: FAIL"; exit 1; }
