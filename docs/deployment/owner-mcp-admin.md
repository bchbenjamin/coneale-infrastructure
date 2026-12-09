# Coneale owner MCP administration

The owner-authenticated registry is served by the existing OAuth service at
https://relay-gcp.bchbenjamin.in/pi/auth/connections. Sign in through the existing
session manager. The first release supports remote public HTTPS Streamable HTTP
MCP servers (no authentication or optional bearer token), explicit read-only
tool selection, and an exact Coneale client identity. Obtain the client ID from
client_capabilities. Tokens and configuration are encrypted using a dedicated
Oracle-local key. The loopback broker uses a distinct random credential.
No model inference, no global tool forwarding, no new public broker port,
no local/private URL, no upstream OAuth or write-tool delegation.

Use Discover tools, review upstream and tool descriptions, then Save reviewed
connection. The provider's readOnlyHint is not a security guarantee; select only
trusted providers and operations. Tool schema/description changes require owner
review. The existing list_integrations and read_integration routes expose selected
tools to only the designated authenticated client with context:read. No change
to the ChatGPT OAuth issuer, resource URI or independent Telegram approvals.
Refresh the ChatGPT connector if it has a stale tool inventory. Removing a
connection prevents subsequent calls, but cannot undo a call already in flight.

## Domain deployment

The fixed Cloudflare Worker at deployment/cloudflare/coneale-admin/worker.mjs
proxies only the owner session and connection pages; it does not proxy the MCP
endpoint, OAuth metadata or private broker. The public OAuth issuer remains
unchanged. Publish the Worker under a preview hostname for code inspection,
then assign only coneale.bchbenjamin.in after the approved Oracle release is
healthy and the origin connection page works. Replace only that hostname's
obsolete Vercel record if Cloudflare requires it; record its old value first.
Do not change relay-gcp or ai subdomains. Validate unauthenticated root redirects,
session login, CSRF, secure cookies, authenticated discovery and call with a
non-sensitive public fixture. Owner must perform login if requested. Do not
claim full deployment before actual browser/domain checks.

### Native Hermes destination
The connection form offers native Hermes identities with an active local
credential carrying context:read. Select the intended native identity;
the registry remains bound to that exact client and reviewed read-only tools.
Native Hermes discovers saved connectors through list_integrations and
uses read_integration. This does not install an arbitrary native MCP process
or support upstream OAuth/write tools. Clients with cached tool lists can
use query_context and read_context_document for owner-soul and shared-skill IDs.
Automated control-plane updates preserve ProtectHome; native profile
installation is a separate owner-user operation.
