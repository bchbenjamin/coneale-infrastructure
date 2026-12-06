---
name: browser-workflow
description: Choose and verify the appropriate installed browser or graphical desktop tools for authorized interactive web tasks; handle ordinary errors, owner verification and tab cleanup.
---

# Browser and desktop workflow

Before browser work, identify the requested node and whether the owner requests
an existing authenticated session or an isolated session. Check actual tool
availability (discover_addons, list_integrations, native MCP tool discovery).
Do not assume that a discovered Playwright server is attached to Chrome.

For ordinary permitted page interactions, prefer the browser tools already
connected to the intended session. Oracle is orchestration-only; use the selected worker's Personal AI MCP routes. The Pi has the verified owner-local helper
`~/.local/bin/hermes-desktop` for Wayland focus, screenshots and input. External
clients can use desktop_action, desktop_plan and desktop_result when advertised.
If a screenshot model is unavailable, use genuine accessibility state or visible
DOM evidence when sufficient; do not invent image observations or coordinates.
An actual native graphical test is distinct from a CDP or HTTP request.

If the page presents a CAPTCHA, security challenge, login confirmation, or
access restriction, stop at that boundary and request the owner's direct
interaction if appropriate. Never switch tools, spoof browser properties or
automate verification to circumvent that restriction. An ordinary browser
network/rendering error on a permitted fixture is not an access denial.
Do not use the owner's profile without authorization, extract cookies or
credentials, or interact with authentication prompts on their behalf.

For form work inspect the exact page, use only known owner-authorized information,
and verify the result. If a tool fails, report its actual error; don't claim
that all available graphical tools failed unless tested. Prefer bounded snapshots,
short output and one current observation rather than retaining repeated full
images or verbose page dumps in context. Close only the tabs and sessions
opened for the task, including on failure; verify closure. If the owner needs
to take over, retain only the necessary tab with their explicit permission.

For a requested personal account, use the existing authenticated graphical profile on the selected worker. Never substitute public search or start a local Oracle browser.
