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

Do not restart browser OAuth for the headless Server. The live Oracle instance reports Beeper 4.3.386. Its public OAuth metadata advertises only `authorization_code`, `none` client authentication and PKCE S256; it does not advertise a device-code or client-credentials grant. The flow already tested for the dedicated Hermes client ends at **“Continue in the app”** and never invokes the registered loopback callback.

This is an upstream headless client-authorization limitation, separate from the Beeper account being signed in and ready. The official auth guide documents token creation in **Beeper Desktop → Settings → Integrations → Approved connections**, or OAuth/PKCE; it does not document a headless Server API to mint and durably store an application token. CLI email setup is account setup, not a supported durable API-token provisioning path: the current CLI source stores the returned Matrix access token as the API bearer. Upstream issue #14 records that such a token can later fail with `Token not found`; issue #48 and PR #49 concern live validation diagnostics, not token provisioning, and PR #49 is still open. Do not repeat account enrollment, reuse the Coneale Tasks credential, copy an unverified Desktop token to this Server, or bypass the server's bearer authentication.

When Beeper provides a supported way to create a durable credential for this headless Server, authorize a distinct Hermes/Coneale grant with only the required `read` and `write` permissions and store it in the protected Oracle MCP environment. Until then, the correct state is unavailable for messaging; do not report successful chat access or delivery.

## Central MCP behavior

`pai_mcp/integrations.py` talks only to the fixed controller-local Oracle endpoint. It does not accept a caller-provided URL or token. Read tools require `beeper:read`; the bounded write allowlist requires `beeper:write`. The `write_integration` MCP tool is side-effecting and client confirmation should remain enabled. Deletion is intentionally excluded. Attachments use the upstream's bounded upload/download tools.

The upstream bearer is provided to the Oracle MCP service through its protected local environment (`PAI_BEEPER_MCP_TOKEN`); it is never committed, returned by MCP, or copied from Coneale Tasks. Existing access tokens are not assumed valid until an authenticated MCP call succeeds.

Credential provisioning must also verify provenance: the cached `hermes_issuer` must match Oracle Beeper's exact loopback issuer at `http://127.0.0.1:23374`. A token issued by the retired Pi-local Beeper endpoint is not valid for Oracle, even when its local expiry is in the future. The provisioning helper refuses issuer mismatches; the rollback-capable Oracle installer removes that exact mismatched cached token from the MCP environment only after backing it up, while preserving every unrelated or separately issued credential. Do not reuse that cached token for another server.

## Verification

1. Check the controller tunnel and Beeper readiness without exposing credentials.
2. Verify authenticated upstream `initialize` and `tools/list` with the dedicated Hermes/Coneale grant.
3. Test account discovery, a bounded chat search, and message retrieval.
4. Test writes only to an owner-selected self-chat or explicitly approved destination.
5. Verify that a client with `beeper:read` cannot call a write tool and that a client without the owner-issued `beeper:write` scope is rejected.
6. Verify native Hermes calls the central Personal AI MCP tools; do not point it at the Pi's test server.

Use Beeper's official MCP and API documentation: <https://developers.beeper.com/desktop-api/mcp/>. Beeper's API write tools act as the owner; keep confirmation enabled in the calling AI client.
