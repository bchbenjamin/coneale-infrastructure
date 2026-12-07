---
name: dogfood
description: "Exploratory browser QA, user journeys, screenshots and usability defects."
---

# dogfood

Test the actual authorized application as a user, including the real login and main flows, keyboard navigation, mobile layout, errors and empty/loading states. Use test fixtures for mutations; never invent credentials or circumvent authentication. Capture concrete evidence and verify the corrected flow. Use available approved browser tools on eligible workers rather than assuming browser_exec exists. Close task-owned tabs and report any untested paths.

Full pinned upstream text: [reference/upstream.md](reference/upstream.md). Read only relevant sections as guidance; no scripts, hooks, automatic installs or extra privileges are implied. Respect current owner intent, project requirements and existing tool authorization.
