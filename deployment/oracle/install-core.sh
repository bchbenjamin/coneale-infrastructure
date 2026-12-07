#!/usr/bin/env bash
# Fresh dedicated cloud VM only; never run on the existing Pi.
set -Eeuo pipefail
umask 077
phase=preflight
trap 'rc=$?; echo "Cloud core install failed: phase=$phase line=$LINENO exit=$rc" >&2; exit "$rc"' ERR
[[ $EUID -eq 0 ]] || { echo "Run using sudo on the new Oracle VM." >&2; exit 2; }
[[ $# -le 2 ]] || { echo "Usage: $0 [--restore|--restore-staging /protected/snapshot.sqlite3]" >&2; exit 2; }
restore=""
staging=false
if [[ $# -ne 0 ]]; then
    [[ $# -eq 2 && ( "$1" == --restore || "$1" == --restore-staging ) && -f "$2" && ! -L "$2" ]] || exit 2
    [[ "$1" == --restore-staging ]] && staging=true
    restore="$(realpath "$2")"
fi
REPO="$(git -C "$(dirname "${BASH_SOURCE[0]}")/../.." rev-parse --show-toplevel)"
REPO_OWNER="$(stat -c %U "$REPO")"
INSTALL=/opt/personal-ai
CONF=/etc/personal-ai
DB=/var/lib/pai-api/control-plane.sqlite3
resume_staging=false
if [[ "$staging" == true && -d "$INSTALL" && -d "$CONF" && ! -e "$DB" && ! -L "$DB" ]]; then
    # Resume only the exact partial staging state produced after source/venv
    # installation. Never treat arbitrary existing files as a resumable setup.
    [[ -x "$INSTALL/.venv/bin/python" && -f "$INSTALL/personal_ai_api/server/app.py" &&
       -f "$INSTALL/pai_mcp/server.py" && -z "$(find "$CONF" -mindepth 1 -print -quit)" &&
       ! -e /etc/systemd/system/personal-ai-api.service &&
       ! -e /etc/systemd/system/personal-ai-mcp.service &&
       ! -e "$DB-wal" && ! -e "$DB-shm" ]] || {
        echo "Existing staging paths do not match the safe resume state." >&2; exit 2;
    }
    for rel in personal_ai_api/server/app.py pai_mcp/server.py requirements.txt; do
        cmp -s "$REPO/$rel" "$INSTALL/$rel" || {
            echo "Installed staging source differs at $rel; inspect manually." >&2; exit 2;
        }
    done
    for account in pai-api pai-mcp; do id "$account" >/dev/null 2>&1 || {
        echo "Staging account $account is missing; inspect manually." >&2; exit 2;
    }; done
    resume_staging=true
fi
if [[ "$resume_staging" != true ]]; then
    [[ ! -e "$INSTALL" && ! -L "$INSTALL" && ! -e "$CONF" && ! -L "$CONF" && ! -e "$DB" ]] || {
        echo "Existing or partial installation detected; do not overwrite it." >&2; exit 2;
    }
fi
if mountpoint -q /mnt/pi_data; then
    echo "Pi data mount detected; use the existing Pi runbook, not the cloud installer." >&2; exit 2
fi
if [[ "$EUID" -eq 0 && "$REPO_OWNER" != root ]]; then
    repo_status="$(runuser -u "$REPO_OWNER" -- git -C "$REPO" status --porcelain --untracked-files=no)"
else
    repo_status="$(git -C "$REPO" status --porcelain --untracked-files=no)"
fi
[[ -z "$repo_status" ]] || { echo "Use a clean reviewed checkout." >&2; exit 2; }
if [[ -n "$restore" ]]; then
    if [[ "$staging" == true ]]; then
        # A staging clone may intentionally preserve unresolved approvals and
        # queued records for read-only migration validation. It remains bound
        # to loopback and receives no node agent or production ingress.
        python3 "$REPO/deployment/backup/control-plane-snapshot.py" verify "$restore"
    else
        python3 "$REPO/deployment/backup/control-plane-snapshot.py" verify "$restore" --quiescent
    fi
fi
if [[ "$resume_staging" != true ]]; then
phase=packages
# Oracle Cloud images may be Oracle Linux, not Debian/Ubuntu. Keep one
# reviewed restore path for both supported families instead of attempting to
# run apt on an OL image. The cloud VM's Python is installed by the OS; the
# application still runs in its own virtual environment.
if command -v apt-get >/dev/null 2>&1; then
    apt-get update
    apt-get install -y python3 python3-venv curl git
elif command -v dnf >/dev/null 2>&1; then
    dnf install -y python3 python3-pip curl git
else
    echo "Unsupported package manager; install Python 3, venv/pip, curl and git first." >&2
    exit 2
fi
phase=source
install -d -m 0755 "$INSTALL"
# Code and Python dependencies must be readable by the isolated service accounts.
# Keep the outer 077 umask for all private configuration and database files.
(
    umask 022
    git -C "$REPO" archive HEAD | tar --no-same-owner --no-same-permissions -xf - -C "$INSTALL"
    python3 -m venv "$INSTALL/.venv"
    "$INSTALL/.venv/bin/pip" install -r "$INSTALL/requirements.txt"
)
phase=accounts
for account in pai-api pai-mcp; do
    if ! id "$account" >/dev/null 2>&1; then
        useradd --system --user-group --home-dir "/var/lib/$account" --create-home --shell /usr/sbin/nologin "$account"
    fi
    install -d -o "$account" -g "$account" -m 0700 "/var/lib/$account"
done
install -d -m 0755 "$CONF"
else
    echo "Resuming the verified incomplete staging install."
fi
phase=state
runuser -u pai-api -- test -x "$INSTALL/.venv/bin/python"
runuser -u pai-mcp -- test -r "$INSTALL/pai_mcp/server.py"
if [[ -n "$restore" ]]; then
    if [[ "$staging" == true ]]; then
        python3 "$INSTALL/deployment/backup/control-plane-snapshot.py" snapshot "$restore" "$DB"
    else
        python3 "$INSTALL/deployment/backup/control-plane-snapshot.py" snapshot "$restore" "$DB" --quiescent
    fi
    chown pai-api:pai-api "$DB"
fi
# Generate a separate local administrator on the destination, without printing keys.
runuser -u pai-api -- env PAI_DB_PATH="$DB" PYTHONPATH="$INSTALL" \
  "$INSTALL/.venv/bin/python" -m personal_ai_api.cli issue-token \
  --client-id "oracle-admin-$(date -u +%Y%m%dT%H%M%SZ)" --client-type admin \
  --scopes nodes:admin,tasks:approve > "$CONF/admin-token"
chmod 0600 "$CONF/admin-token"
printf 'PAI_DB_PATH=%s\n' "$DB" > "$CONF/api.env"
# Enrollment is intentionally disabled. Restored Pi node tokens remain usable.
printf 'PAI_API_URL=http://127.0.0.1:8000\n' > "$CONF/mcp.env"
chown root:pai-api "$CONF/api.env"
chown root:pai-mcp "$CONF/mcp.env"
chmod 0640 "$CONF/"{api,mcp}.env
phase=services
install -m 0644 "$INSTALL/deployment/oracle/personal-ai-api.service" /etc/systemd/system/personal-ai-api.service
install -m 0644 "$INSTALL/deployment/systemd/personal-ai-mcp.service" /etc/systemd/system/personal-ai-mcp.service
install -d -o root -g root -m 0755 /usr/local/libexec
install -m 0750 "$INSTALL/deployment/oracle/sync-owner-soul.py" /usr/local/libexec/coneale-sync-owner-soul.py
install -m 0644 "$INSTALL/deployment/oracle/coneale-owner-soul-sync.service" /etc/systemd/system/coneale-owner-soul-sync.service
install -m 0644 "$INSTALL/deployment/oracle/coneale-owner-soul-sync.path" /etc/systemd/system/coneale-owner-soul-sync.path
install -d -o root -g pai-mcp -m 0750 /var/lib/pai-mcp/owner
systemctl daemon-reload
systemctl start coneale-owner-soul-sync.service
systemctl enable --now coneale-owner-soul-sync.path
systemctl enable --now personal-ai-api.service personal-ai-mcp.service
phase=verification
for attempt in {1..20}; do
    if curl --noproxy '*' -fsS --max-time 2 http://127.0.0.1:8000/health >/dev/null 2>&1 &&
       [[ "$(curl --noproxy '*' -s -o /dev/null -w '%{http_code}' --max-time 2 http://127.0.0.1:8765/mcp)" == 401 ]]; then
        echo "Core API and authenticated MCP ready on loopback."
        if [[ "$staging" == true ]]; then
            echo "STAGING RESTORE: unresolved work was preserved; do not attach a node or public ingress."
        fi
        echo "State: $DB; admin credential: $CONF/admin-token (not displayed)."
        echo "Configure private transport and verify actual client calls before public exposure."
        exit 0
    fi
    sleep 1
done
echo "Core readiness failed; inspect systemd status locally." >&2
exit 1
