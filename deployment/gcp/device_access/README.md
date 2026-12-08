# GCP device relay

## Oracle ingress migration status (2026-12-08)

The owner authorized a staged direct Oracle Cloudflare Tunnel for Coneale.
The Oracle local origin proxy is installed and verified on loopback port
18087, including OAuth metadata, the existing MCP 401 resource challenge,
private-introspection rejection and deny-by-default routing. The signed
Cloudflare `cloudflared` package is installed on Oracle, but the connector is
not enabled because the available Cloudflare OAuth token lacks Cloudflare
Tunnel Edit and DNS Edit permissions. The public `/pi` route has not been
changed; the existing GCP tunnel remains the active fallback for current
traffic, and `/gateway/*` and portfolio routing have not been altered.

After the owner supplies scoped Cloudflare access, first bring up and test the
Oracle origin hostname, then attach only the `/pi/*` and OAuth metadata paths
to the direct-ingress Worker. Keep `/gateway/*` and portfolio on their current
GCP origins. Remove old GCP Coneale routes only after public authenticated
MCP, OAuth and real worker execution pass through Oracle.

This is the device-access project, independent of `/opt/ai-gateway`. GCP is
the public Cloudflare Tunnel/Nginx edge. The canonical Hermes API, Personal AI
API and MCP are on Oracle `hermes-agent` (`100.124.153.66`) and are served to
the tailnet by Tailscale Serve at
`https://hermes-agent.tail7fd6e5.ts.net`. Nginx verifies the Serve
certificate and forwards only the allowlisted Hermes paths. It preserves
OAuth bearer authentication, Origin, session and MCP protocol headers, SSE
streaming, and request cancellation/connection closure. Tailscale Funnel is
disabled; the application endpoints remain authenticated.

## Current public routing

The existing hostname and OAuth issuer are preserved:

| Public URL | Current upstream | Authentication |
| --- | --- | --- |
| `https://relay-gcp.bchbenjamin.in/pi/api/<approved-path>` | Oracle Tailscale Serve `/` (TLS-verified) | Hermes/Personal AI bearer or OAuth introspection on Oracle |
| `https://relay-gcp.bchbenjamin.in/pi/mcp/mcp` | Oracle Tailscale Serve `/mcp` (TLS-verified) | OAuth/scoped bearer validated by the MCP service |
| `https://relay-gcp.bchbenjamin.in/pi/auth`, `/pi/token`, discovery and JWKS | Oracle `100.124.153.66:18083` over Tailscale | Existing owner login, consent, PKCE and issuer/audience checks |
| `https://relay-gcp.bchbenjamin.in/gateway/*` | Independent GCP AI Gateway staging service | Gateway API credential; no personal context or device authority |

The GCP OAuth process remains installed as a recovery copy and as a private
compatibility endpoint, but public Hermes authorization routes now go to the
Oracle service. The private token introspection listener is never proxied
publicly. No Cloudflare DNS, tunnel, firewall or billing settings were changed
for this cutover.

The production route was switched on 2026-12-03 after a Tailscale TLS test.
Public verification returned HTTP 200 for authorization-server, protected-
resource and OIDC metadata; unauthenticated MCP returned HTTP 401 with the
protected-resource challenge. The existing ChatGPT OAuth connector then read
its current scopes and the live Pi node through Oracle, and submitted a real
Pi `uptime` task which completed successfully. The source and Oracle SQLite
databases are still divergent; see the migration runbook before retiring any
Pi services.

## Network and services

- `device-access-proxy.service` is an unprivileged Nginx process bound only to
  the GCP Tailscale IP on port 18080. Its catch-all path returns 404.
- `device-access-cloudflared.service` connects the existing Cloudflare named
  tunnel to that Tailscale-only listener. Do not change tunnel configuration
  or public records as part of host maintenance.
- `hermes-auth.service` on Oracle binds to its Tailscale address on 18083
  (public OAuth routes via Nginx) and 18084 (private token introspection).
- Oracle Tailscale Serve publishes only the API/MCP Caddy routes to the
  tailnet. It does not expose Beeper, arbitrary ports, or the Pi's desktop.
- The Pi remains an outbound execution node. No SSH reverse tunnel is needed
  for public Hermes ingress. SSH remains separately available for
  administration and recovery.

The separate AI Gateway may use the same GCP reverse proxy only for its
explicit `/gateway/` staging route. It retains its own service account,
configuration, client credential and runtime. Never pass Personal AI
credentials to it or use it to execute device operations.

## Install or reproduce

Transfer this directory from the checked-out `bchbenjamin/agent` repository
to GCP and run `sudo bash install-gcp.sh`. Its upstream defaults are the
Oracle Hermes Tailscale Serve IP/name; overrides are `HERMES_SERVE_IP` and
`HERMES_SERVE_DNS_NAME`. The installer validates the tailnet address, the
`.ts.net` certificate name, the GCP Tailscale listener and `ens4`, backs up
the existing proxy configuration, preserves an installed OAuth include, and
does not create cloud resources or change firewall/DNS settings.

The Pi's old Tailscale Serve route and local production services are retained
for rollback and local integrations. Do not direct the public relay back to
the Pi until control-plane state has been reconciled and a fresh public MCP
task test passes.

## Operations and rollback

Check the proxy with `sudo systemctl status device-access-proxy` and validate
its configuration with `sudo nginx -t -c /etc/device-access/nginx.conf`.
The pre-Oracle Nginx and OAuth route files are backed up root-only in
`/var/backups/device-access/`. To roll back the public device routes, restore
the matching pre-cutover `nginx.conf` and `hermes-auth.locations.conf` pair,
run `nginx -t -c /etc/device-access/nginx.conf`, then reload only
`device-access-proxy.service`. This returns public API/MCP and OAuth traffic
to the prior Pi/GCP path; do not remove the Oracle service or its database.

`sudo systemctl status device-access-cloudflared` checks the named tunnel.
`sudo journalctl -u device-access-proxy -u device-access-cloudflared` shows
transport health; redact request data before sharing logs. Do not enable
Funnel, bind Nginx to a public/VPC interface, or expose ports 8000, 8642,
8765, 18083 or 18084 directly.

## Outstanding migration gates

- The Pi and Oracle control-plane databases both pass integrity and audit
  checks, but have diverged since the staging snapshot. Do not overwrite
  either database. Two stale Pi approval-required probes were canceled via
  the owner-only API; two higher-impact requests remain approval-required.
  Reconcile task and audit history before disabling the Pi API/MCP.
- Oracle Hermes inference completed a real Personal AI MCP tool cycle and
  read-only Pi uptime task. Telegram polling was transferred to Oracle;
  Oracle logs show polling connected, its webhook is unset, and the Pi
  gateway is stopped and disabled from autostart. An owner-initiated Telegram
  reply test remains pending.
- The official Beeper Server x86-64 stable and nightly artifacts currently
  fail `execve` on Oracle Linux with `ENOEXEC`; the Pi Beeper installation
  remains in service. Do not retire it until a working, authenticated Oracle
  headless server passes read-only account/message checks.
- OCI instance-principal access on `oci-beeper` can list regions but lacks
  Compute and Limits read authorization. The Ampere worker is not operational
  until an owner-authorized policy grants only the necessary inspect/create
  rights in the intended compartment and the Always Free quota is confirmed.
