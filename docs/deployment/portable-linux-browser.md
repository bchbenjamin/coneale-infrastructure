# Portable Linux browser and desktop workers

The controller stays on Oracle; enroll ordinary Linux users as execution workers. Use the same reviewed repository on amd64 or arm64, not a copy of the Pi's credentials, home, database, keyring or profile. A worker needs its own owner-issued node credential and verified connection to the controller. Follow the existing worker enrollment guide; pass the current verified controller API URL as the second argument to enroll-linux-worker.sh (or set CONEALE_WORKER_API_URL); no stale default is used. Do not run the unified control-plane installer on a worker.

## Install or upgrade the helpers

From a reviewed Coneale Infrastructure checkout, logged in as the normal worker user:

```sh
bash deployment/install/install-linux-browser-tools.sh --browser-only
# Optional, on a supported Wayland desktop:
bash deployment/install/install-linux-browser-tools.sh --desktop
```

Browser-only requires Linux Python 3.10+, a working user systemd manager, a signed Chrome/Chromium installation for the architecture, and enough available RAM. Headed mode additionally needs an active graphical session. The browser uses the existing Chrome sandbox, a dedicated profile, private CDP pipes and an application-owned socket, not a public debug port. For non-root containers without a working user systemd manager, report unsupported; do not disable the browser sandbox or run as root to force it to work.

Desktop mode additionally needs a single unambiguous Wayland session, grim, system Python Pillow, reviewed architecture-compatible computer-use-linux and wayland-mcp binaries, and Python 3.11+ with mcp. Install those dependencies from reviewed upstream packages/releases, not an unverified remote install script. Existing compatible MCP Python is reused. If none exists, create a user-local environment:

```sh
python3 -m venv ~/.local/share/coneale-browser-tools/venv
~/.local/share/coneale-browser-tools/venv/bin/python -m pip install 'mcp==1.30.0'
```

The helper discovers real session variables instead of assuming a Pi Labwc display. Native wlroots input requires a supported compositor and single unrotated 1x output; it is not a universal X11/KDE/GNOME solution. Fedora KDE/Wayland may not support grim or the required native Wayland protocols; those backends must be tested before enabling desktop use there. Headless browser mode is independent. Multi-output/scaled sessions fail closed for native input. Do not transfer personal profiles to restricted workers. On Nodaroo the current root/container/systemd situation may prevent launch; use an eligible non-root supported environment, not a bypass.

## Acceptance and operations

Run `coneale-browser doctor` and (if installed) `coneale-desktop doctor '{}'`. These are prerequisites, not proof of working screenshots. Run the committed self-contained local acceptance fixture:

```sh
python3 deployment/install/verify-linux-browser-tools.py
python3 deployment/install/verify-linux-browser-tools.py --headed
/usr/bin/python3 deployment/install/verify-linux-browser-tools.py --desktop
```

For manual browser QA, create a trusted local HTTP fixture, start `coneale-browser start --qa` (add --headed only when explicitly desired), navigate, inspect, type, click, screenshot and verify server-observed form result. Close the session and verify socket/unit removal. For graphical QA use native exact-window focus, screenshot coordinates, native click/scroll/drag and check actual events. Test only the owned fixture. The Pi has passed the preceding native screen-coordinate test (Dec 6); other nodes have not.

MCP browser_start/browser_fetch support qa=true for isolated credential-free localhost QA. get_task returns validated MCP ImageContent for actual browser screenshots and desktop screenshots/plans. Existing terminal scope and task authorization remain enforced. Refresh the external client tool schema if newer methods are absent; a server source change cannot guarantee ChatGPT's connected wrapper exposes them. Prefer an actual MCP image over printing base64 in text. Use only existing authorized execution routes.

For the owner's authenticated Chrome profile, desktop tools are the route when the owner explicitly authorizes interaction. If the keyring, login or a verification challenge appears, stop and let the owner resolve it directly. No credential extraction, keyring reset, remote-debugging attachment to the personal profile, or automated verification. Keep all task-owned windows tracked, preserve other windows and close owned sessions after work.

The installer makes no node registrations, privilege changes, public listeners, or automatic capability claims. It preserves prior helper files in an owner-private backup directory. Reinstalling reviewed helper code on a worker is separate from upgrading the Oracle MCP server. Test each enrolled machine before relying on its reported capabilities.
