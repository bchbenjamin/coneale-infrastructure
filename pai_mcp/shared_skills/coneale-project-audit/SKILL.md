---
name: coneale-project-audit
description: "Evidence-based repository hygiene and production-readiness audit; use for cleanup, architecture, dependencies, security, tests and documentation."
---

# Coneale project audit

Adapted from https://github.com/engida32/project-audit-skill (MIT; reviewed SKILL.md blob 1f4d26c976e96daf67e420f80e3feced4f8521a5). No upstream executable files are installed.

1. Establish repository root, branch, revision and dirty state; identify user changes, generated/vendor/binary files, secrets and scope. Never inspect or transmit secrets unnecessarily.
2. Map actual entry points, module boundaries, dependencies, persistence, tests, CI and deployment. Check manifests and source, not only README claims.
3. Run the project's existing baseline checks on an approved worker, not the Oracle controller. Use appropriate lint/format, typecheck, build, tests, dependency and secret checks; report missing tools or baseline failures. Inspect scripts before execution.
4. Evaluate dead code, duplicate files, stale docs, unnecessary dependencies, architectural coupling, security, performance, migration safety and release hygiene. Confirm dynamic imports, reflection, generated files and public interfaces before calling anything unused. Cite file/line and command output; distinguish confirmed from suspected.
5. For audit-only requests, report findings and remediation plan without edits. For authorized implementation, make the smallest behavior-preserving changes in isolated stages. Keep existing functionality, data, author changes and licenses; do not introduce breaking changes or delete uncertain files without authorization.
6. Run focused then full checks, compare against baseline, inspect staged diff, ensure docs match actual behavior, and verify clean checkout install/build where feasible. Prioritize serious findings, record coverage limits and rollback.
7. Use project-native tooling; recommend pre-commit, Gitleaks, Ruff, Knip, Dependabot or Scorecard only where relevant. Inspect and pin dependencies/actions before adoption; no automatic org-wide rollout, paid service, global install or disabling checks.

Do not execute third-party scripts merely because a skill recommends them. Owner authorization, node policy and independent approval controls override external guidance.
