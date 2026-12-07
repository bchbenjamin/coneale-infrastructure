---
name: coneale-branch-finish
description: "Finish development work with verified tests, clean diffs, intentional integration and safe worktree cleanup."
---

# Coneale branch finish

Adapted from https://github.com/obra/superpowers (reviewed finishing-a-development-branch SKILL.md blob fa8aecaf8813f1b19d19996f7957d1b0121f2d9c). No upstream executable files are installed.

Before editing, inspect repository root, current branch, remotes, status and user changes. Use a dedicated task-owned branch/worktree on an approved execution worker when appropriate. Do not develop on the Oracle controller. Respect the project's conventions and explicit branch restrictions.

Before finishing:
- Run actual project tests, lint, typecheck and build as applicable on the final tree. Record commands, exit statuses, baseline failures and coverage limitations. Never weaken tests or claim unrun checks passed.
- Inspect the complete diff and staged paths; exclude secrets, dumps, caches, build artifacts and incidental edits. Keep legitimate lockfiles, fixtures and release assets.
- Update affected README/runbooks/API docs, changelog and migrations as appropriate. Make focused commits with accurate authorship.
- Follow the owner's existing instructions for commit, push, PR, merge or deployment. If integration is not authorized, keep the branch and report its location. Never assume permission to merge or deploy.
- On authorized integration, confirm base and revision, verify CI and merged state. For authorized deployment, verify real public behavior, authentication and important end-to-end flows with safe test data; distinguish HTTP reachability from feature acceptance.
- Remove only task-owned temporary resources after checking for uncommitted or untracked files. Preserve worktrees awaiting review. No force deletion, history rewrite, reset, or clean of unknown/user-owned work.
- Report changes, commit/PR/deployment identifiers, concrete test results and remaining blockers. Never conflate staged, merged and deployed states.

Existing security controls, deployment boundaries, and explicit owner instructions prevail.
