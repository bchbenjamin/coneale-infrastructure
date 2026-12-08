#!/usr/bin/env bash
# Retired: Pi-local Beeper socket bridge is not the production messaging route.
# This script intentionally makes no changes to installed services or data.
set -euo pipefail
cat >&2 <<'MSG'
Pi-local Beeper MCP migration is retired.
Oracle Beeper is authoritative. Configure its owner-authorized upstream OAuth
grant on the Oracle controller, then use the central Personal AI MCP with
beeper:read / beeper:write scopes. This script does not stop, uninstall, or
modify any existing Pi Beeper profile or service.
MSG
exit 2
