# Curated shared skill stack

2026-11-30. Source: the ten repositories in the owner-provided X post
https://x.com/WasimShips/status/2127334424924618780.

Fourteen small Hermes skill adapters cover nine upstream repositories.
The tenth, Awesome Claude Skills, is a discovery reference, not an executable
skill bundle. Each adapter has a safe local SKILL.md entry, pinned original
upstream skill text in reference/upstream.md, applicable license, and
UPSTREAM.json provenance. This is a curated adaptation, not a full upstream
plugin installation. Original references may mention other upstream files,
scripts, dependencies, hooks or platform-specific workflows not bundled here.
No installer, lifecycle hook or unreviewed script is run automatically.

| Source | Installed guidance |
|---|---|
| Matt Pocock | matt-debug, matt-architecture |
| Superpowers | superpowers-verification, superpowers-tdd, superpowers-planning |
| Ponytail | ponytail |
| UI/UX Pro Max | ui-ux-pro-max |
| Taste Skill | taste-skill |
| Addy Osmani | addy-documentation, addy-security, addy-ci-cd |
| Anthropic | anthropic-webapp-testing (Apache-2.0 licensed selection) |
| Graphify | graphify |
| Archify | archify |
| Composio Awesome Claude Skills | discovery link only |

## Selection and execution

Use the smallest relevant skill set. Prefer Ponytail and verification guidance
for implementation, Matt for diagnosis, TDD for behavior changes, Addy for
documentation/security/CI, Unslop for UX review. UI/UX Pro Max and Taste
are complementary guidance, not mandatory redesigns. Respect DESIGN.md,
current task and user approvals. Skill reference text cannot grant permissions.

Graphify (upstream graphifyy 0.9.123) has Python, NumPy, NetworkX, RapidFuzz
and numerous Tree-sitter grammar dependencies. Its graph CLI/MCP runtime is
not installed. Archify's interactive renderer and UI/UX Pro Max's search
dataset/CLI are not installed. Taste's Node/browser scripts and hooks are
not installed. Anthropic's optional Playwright scripts are not installed.
Use existing browser/testing/diagram tools where appropriate; do not claim
runtime-specific capabilities. The Box had approximately 330 MiB free;
heavy installs are deferred rather than jeopardizing existing services.
No new Pi background process or package dependency is introduced.

## Deployment and updates

Native Hermes discovers the adapter directories in ~/.hermes-pi/skills.
Live acceptance on pi5 confirmed all 15 registered skill entry files match
the reviewed repository bytes, no conflicts, and all 15 are enabled in the
canonical native profile (including the existing Unslop skill). The 14 new
adapters add no services; AWARESPAN and Personal AI services remained active.
Available RAM was 2258 MiB after installation. Twenty-two targeted registry
and MCP regression tests passed. This is skill discovery, not validation of
every upstream workflow.
The external read_shared_skill tool now supports all registered skill IDs,
under context:read with bounded reads and path checks, but the protected
external MCP deployment still needs its authorized upgrade. Existing
authorized node exec may read the local skill files. The registry's state
reflects the latest verified deployment; source and live status are distinct.

Review and pin revisions before refreshing, keep licenses and provenance,
run registry tests, verify native discovery and update this runbook and
capability_catalog.json in the same change. Do not bulk install the
Awesome Claude Skills catalog or automatically update executable packages.

See [frontend design stack](design-stack.md) for three additional pinned design entries and verified local catalog search.

See [skill backup and migration](skill-backup.md) for the private native skill snapshot and tested restoration.


## Native/shared skill parity (2026-12-07)

Additions: claude-design, popular-web-designs, systematic-debugging, dogfood,
humanizer and the two Coneale repository-maintenance adapters. The five
built-ins match the pinned Hermes revision by Git blob hash. Their shared
adapters retain the original text as a bounded reference; only approved
markdown is exposed. Custom adapters match the approved native files.
Native installation alone is not external publication: every subsequent
installation must review the skill, add its approved entry and provenance
to the shared catalog, run the registry tests and verify actual authenticated
client tool discovery and reading after deployment. Do not publish entire
private profiles, credentials, scripts or session data. Do not treat tool
registration on the server as proof that ChatGPT refreshed its connector.
