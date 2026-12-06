#!/usr/bin/env bash
# Install only reviewed worker-side helper code; no root, daemon or credential changes.
set -Eeuo pipefail
umask 077
[[ "$(uname -s)" == Linux && "$(id -u)" != 0 ]] || { echo "Run as the enrolled normal Linux user." >&2; exit 2; }
mode="${1:---browser-only}"
[[ "$mode" == --browser-only || "$mode" == --desktop ]] && [[ $# -le 1 ]] || { echo "Usage: $0 [--browser-only|--desktop]" >&2; exit 2; }
repo="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)"
export PATH="$HOME/.local/bin:$PATH"
bin="$HOME/.local/bin"
base="$HOME/.local/share/coneale-browser-tools"
for x in python3 systemctl systemd-run; do command -v "$x" >/dev/null || { echo "Missing $x" >&2; exit 2; }; done
python3 -c 'import sys; assert sys.version_info >= (3,10)'
systemctl --user show-environment >/dev/null || { echo "No user systemd manager; this runtime is not supported." >&2; exit 2; }
browser=""
for x in google-chrome-stable google-chrome chromium chromium-browser; do
  if command -v "$x" >/dev/null; then browser="$(command -v "$x")"; break; fi
done
[[ -n "$browser" ]] || { echo "Install a signed Chrome or Chromium package for your architecture first." >&2; exit 2; }
# Browser profiles are untouched. Don't change a helper while an owned session is active.
sessions="$(systemctl --user list-units 'hermes-browser-*' --no-legend)"
[[ -z "$sessions" ]] || { echo "Close existing agent-owned browser sessions first." >&2; exit 2; }
desktop_python=""
if [[ "$mode" == --desktop ]]; then
  for x in grim computer-use-linux wayland-mcp; do command -v "$x" >/dev/null || { echo "Missing reviewed desktop backend: $x" >&2; exit 2; }; done
  /usr/bin/python3 -c 'import PIL' || { echo "Install Pillow for system Python first." >&2; exit 2; }
  for py in "$HOME/.local/share/personal-ai-worker/.venv/bin/python" "$base/venv/bin/python" /opt/personal-ai/.venv/bin/python "$(command -v python3)"; do
    if [[ -x "$py" ]] && "$py" -c 'import mcp,sys; assert sys.version_info >= (3,11)' >/dev/null 2>&1; then desktop_python="$py"; break; fi
  done
  if [[ -z "$desktop_python" ]]; then
    echo "Missing MCP Python runtime. Create $base/venv and install mcp==1.30.0 there, then rerun." >&2
    exit 2
  fi
  # Require real Wayland session, not a fabricated display. Supported layout is one 1x output.
  python3 -c 'import os,pathlib; p=pathlib.Path("/run/user")/str(os.getuid()); assert len([x for x in p.glob("wayland-*") if x.is_socket()])==1, "No unique Wayland session"'
fi
install -d -m 0700 "$bin" "$base"
backup="$(mktemp -d "$base/backup.XXXXXXXX")"
for name in hermes-browser hermes-desktop; do
  [[ ! -e "$bin/$name" ]] || cp -p "$bin/$name" "$backup/$name"
done
for pair in coneale-browser:hermes-browser coneale-desktop:hermes-desktop; do
  alias="${pair%%:*}"; target="${pair#*:}"
  if [[ -e "$bin/$alias" || -L "$bin/$alias" ]]; then
    [[ -L "$bin/$alias" && "$(readlink "$bin/$alias")" == "$target" ]] || { echo "Existing alias conflict: $alias" >&2; exit 2; }
  fi
done
if [[ -L "$bin/hermes-browser" || -L "$bin/hermes-desktop" ]]; then echo "Unexpected legacy symlink; preserve it." >&2; exit 2; fi
stage="$(mktemp -d "$base/stage.XXXXXXXX")"
trap 'rm -f -- "$stage/hermes-browser" "$stage/hermes-desktop"; rmdir -- "$stage"' EXIT
install -m 0700 "$repo/integrations/browser/controller.py" "$stage/hermes-browser"
if [[ "$mode" == --desktop ]]; then
  { printf '#!%s\n' "$desktop_python"; tail -n +2 "$repo/integrations/desktop/controller.py"; } > "$stage/hermes-desktop"
  chmod 700 "$stage/hermes-desktop"
fi
python3 - "$stage/hermes-browser" "$stage/hermes-desktop" <<'PY'
import pathlib,sys
for name in sys.argv[1:]:
    p=pathlib.Path(name)
    if p.exists():compile(p.read_text(),str(p),"exec")
PY
"$stage/hermes-browser" doctor
if [[ "$mode" == --desktop ]]; then
  "$stage/hermes-desktop" doctor '{}' | python3 -c 'import json,sys; r=json.load(sys.stdin); assert r["ok"]; print("Desktop doctor returned a valid result; live input/capture still require acceptance.")'
fi
mv -f "$stage/hermes-browser" "$bin/hermes-browser"
if [[ "$mode" == --desktop ]]; then mv -f "$stage/hermes-desktop" "$bin/hermes-desktop"; fi
bash "$repo/deployment/install/install-coneale-command-aliases.sh"
echo "Installed $mode from reviewed checkout. Prior helpers saved in $backup. No new daemon or browser profile."
echo "Run an isolated local fixture before treating this worker as browser/desktop ready."
