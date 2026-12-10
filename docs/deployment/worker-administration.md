# Privileged worker administration
The existing user-level exec/shell and root-owned helper restrictions remain.
The new admin_exec operation supports exact absolute executable argv and a
1–110 second timeout, including arbitrary owner-approved root commands.
package_manage supports install, upgrade and exact removal of named Debian
packages. Both require terminal:execute, services:manage and independent
owner approval, even for trusted clients. No raw credentials in requests.

The controller signs only a running, approved task. Ed25519 tickets bind the
worker ID, task ID, operation, exact payload and expiry. A separately installed
root-owned helper verifies the signature against its provisioned public key,
then launches the reviewed operation through the system service manager.
Root-only receipts prevent replay. If a result times out, inspect the existing
receipt and actual state; never assume failure means no change occurred.

## Provisioning (owner administrator, once)
Use an exact clean reviewed main checkout. On the Oracle controller run
deployment/install/provision-worker-admin.py controller in a local root
terminal; it generates/reuses the protected signing key and exports only the
public PEM. Install the reviewed control-plane release via the existing
approval mechanism. Transfer only worker-admin-public.pem to the worker.
On Pi5 run deployment/install/provision-worker-admin.py worker with
--node-id pi5 and --public-key pointing to that PEM in a local root terminal.
The installer backs up the worker files, updates only named components,
restarts active supported worker services and restores files on failure.
Never provision an execution helper on the Oracle control plane. The current
installer targets the existing root-managed Linux Pi service units; other
worker configurations require a reviewed installer for their service model.
Do not grant the ordinary execution identity passwordless unrestricted root.

## Acceptance (not established by local tests)
Check worker_admin_ready on the actual heartbeat, then submit an independently
approved admin_exec task for /usr/bin/id -u, timeout 10; verify output 0.
Submit package_manage {"action":"remove","packages":["firefox"]} and approve
the exact operation. Verify dpkg-query reports Firefox no longer installed.
No autoremove or purge is used. Never blindly repeat an uncertain operation.
