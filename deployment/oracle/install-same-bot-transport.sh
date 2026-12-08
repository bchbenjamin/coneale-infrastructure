#!/usr/bin/env bash
# Owner-local, pinned native transport deployment; no bot credential changes.
set -Eeuo pipefail
umask 077
[[ $(id -u) == 0 && $(hostname -s) == hermes-network-vnic ]]
stage=$(realpath -- "$1")
backup=$(realpath -- "$2")
[[ "$backup" == /var/backups/hermes-owner-controls.* && -d "$backup" ]]
native=/home/opc/.hermes/hermes-agent
adapter="$native/plugins/platforms/telegram/adapter.py"
helper="$native/plugins/platforms/telegram/owner_approval_transport.py"
service=hermes-gateway-oracle.service
userctl() { runuser -u opc -- env XDG_RUNTIME_DIR=/run/user/1000 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus systemctl --user "$@"; }
[[ $(id -u opc) == 1000 && -f "$adapter" && ! -L "$adapter" ]]
[[ ! -e "$helper" || ( -f "$helper" && ! -L "$helper" ) ]]
userctl is-active --quiet "$service"
# Do not alter an unsupported native configuration or force it into polling mode.
[[ $(runuser -u opc -- git -C "$native" rev-parse HEAD) == caafe5389ae585ef77387a962aee05b1bcf17029 ]]
relay_ready=0
for _ in $(seq 1 25); do
 if python3 - <<'PY'
import json,urllib.request
try:
    with urllib.request.urlopen("http://100.124.153.66:18083/health",timeout=3) as response:
        data=json.load(response)
    assert data.get("revision")=="owner-controls-v8" and data.get("same_bot_relay") is True
except Exception:
    raise SystemExit(1)
PY
 then relay_ready=1; break; fi
 sleep 2
done
[[ "$relay_ready" == 1 ]] || { echo 'Owner relay not listening; leaving native gateway untouched.' >&2; exit 1; }
python3 "$stage/deployment/oracle/patch-same-bot-adapter.py" "$adapter" "$backup/adapter.patched.py"
python3 - "$stage/deployment/oracle/same-bot-polling.py" <<'PY'
import pathlib,sys
compile(pathlib.Path(sys.argv[1]).read_text(),sys.argv[1],"exec")
PY
cp -a -- "$adapter" "$backup/native-adapter.before.py"
had_helper=0
if [[ -f "$helper" ]]; then cp -a -- "$helper" "$backup/native-transport.before.py"; had_helper=1; fi
restore() {
 set +e
 echo 'Native polling integration did not become healthy; restoring original gateway files.' >&2
 cp -a -- "$backup/native-adapter.before.py" "$adapter"
 if [[ "$had_helper" == 1 ]]; then cp -a -- "$backup/native-transport.before.py" "$helper"; else rm -f -- "$helper"; fi
 userctl reset-failed "$service"
 userctl restart "$service"
 if userctl is-active --quiet "$service"; then echo 'Original native gateway restarted.'; else echo 'Native gateway restart not verified; check the user service.' >&2; fi
 return 1
}
# Explicit checks, including when this script is called from a conditional.
install -o root -g root -m 0644 "$stage/deployment/oracle/same-bot-polling.py" "$helper" || { restore; exit 1; }
install -o root -g root -m 0644 "$backup/adapter.patched.py" "$adapter" || { restore; exit 1; }
userctl reset-failed "$service" || { restore; exit 1; }
userctl restart "$service" || { restore; exit 1; }
for _ in $(seq 1 30); do
 if userctl is-active --quiet "$service" && python3 - <<'PY'
import json,urllib.request
try:
    with urllib.request.urlopen("http://100.124.153.66:18083/health",timeout=3) as response:
        data=json.load(response)
    assert data.get("same_bot_polling") is True
except Exception:
    raise SystemExit(1)
PY
 then
  echo 'Native gateway is active and the existing bot is polling through the isolated approval relay.'
  exit 0
 fi
 sleep 2
done
restore
exit 1
