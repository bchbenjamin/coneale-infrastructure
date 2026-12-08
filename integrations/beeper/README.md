# Oracle Beeper Messaging Integration

Beeper on the Oracle VM is the authoritative messaging source for Coneale. The Pi is an optional execution worker and must not route agent messaging through its local test profile.

## Current endpoints and authorization

- Beeper Client API/MCP: controller loopback `http://127.0.0.1:23374` and `/v0/mcp`.
- Controller-to-Beeper transport: restricted private VCN SSH tunnel to Beeper VM loopback; do not expose either port publicly.
- Upstream OAuth issuer: `http://127.0.0.1:23374`.
- Upstream access uses Beeper authorization-code OAuth with PKCE S256 and the independently granted `read` and `write` scopes.
- Hermes' own Personal AI MCP clients additionally require owner-issued `beeper:read` and, separately, `beeper:write` scopes. Those Coneale scopes do not replace Beeper's upstream grant.

Never reuse the Coneale Tasks token or credentials. Do not log out the existing Beeper target, reset its profile, remove connected accounts, or repeat account enrollment to repair a client grant.

## OAuth authorization behavior

Hermes registers an independent OAuth client named for the Coneale/Hermes integration. Its loopback callback must be reachable from the browser through the temporary SSH port forward, and the authorization URL must use the exact issuer and port advertised by Beeper. Do not probe or reopen a one-time authorization URL after the owner has approved it; start a fresh flow if its short-lived code expires.

The Beeper Server headless consent page may display **“Continue in the app”** without returning an authorization code. That is a known headless-server limitation: the owner must complete the client approval in Beeper's app UI. This does not mean the existing Beeper account is logged out, and does not call for account re-enrollment. If the app approval cannot be completed, the OAuth client grant is still pending and MCP calls must remain unconfigured.

## Central MCP behavior

`pai_mcp/integrations.py` talks only to the fixed controller-local Oracle endpoint. It does not accept a caller-provided URL or token. Read tools require `beeper:read`; the bounded write allowlist requires `beeper:write`. The `write_integration` MCP tool is side-effecting and client confirmation should remain enabled. Deletion is intentionally excluded. Attachments use the upstream's bounded upload/download tools.

The upstream bearer is provided to the Oracle MCP service through its protected local environment (`PAI_BEEPER_MCP_TOKEN`); it is never committed, returned by MCP, or copied from Coneale Tasks. Existing access tokens are not assumed valid until an authenticated MCP call succeeds.

## Verification

1. Check the controller tunnel and Beeper readiness without exposing credentials.
2. Verify authenticated upstream `initialize` and `tools/list` with the dedicated Hermes/Coneale grant.
3. Test account discovery, a bounded chat search, and message retrieval.
4. Test writes only to an owner-selected self-chat or explicitly approved destination.
5. Verify that a client with `beeper:read` cannot call a write tool and that a client without the owner-issued `beeper:write` scope is rejected.
6. Verify native Hermes calls the central Personal AI MCP tools; do not point it at the Pi's test server.

Use Beeper's official MCP and API documentation: <https://developers.beeper.com/desktop-api/mcp/>. Beeper's API write tools act as the owner; keep confirmation enabled in the calling AI client.
