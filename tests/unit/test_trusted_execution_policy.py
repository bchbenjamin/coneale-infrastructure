import json

import pytest

from control_plane.authorization.scopes import (
    ScopeValidator,
    is_trusted_execution_client,
    parse_trusted_execution_policy,
)


CLIENT_ID = "oauth-7555f9201071d30019d85cbc"
ISSUER = "https://relay-gcp.bchbenjamin.in/pi"
OWNER = "hermes-owner"


def test_trust_is_bound_to_exact_oauth_client_owner_and_issuer():
    policy = parse_trusted_execution_policy(
        json.dumps(
            {
                "version": 1,
                "trusted_clients": [
                    {"client_id": CLIENT_ID, "user": OWNER, "issuer": ISSUER}
                ],
            }
        )
    )
    identity = {
        "client_id": CLIENT_ID,
        "client_type": "external-brain",
        "user": OWNER,
        "oauth_issuer": ISSUER,
    }
    assert is_trusted_execution_client(identity, policy)
    assert not is_trusted_execution_client({**identity, "client_id": "other"}, policy)
    assert not is_trusted_execution_client({**identity, "user": "another-owner"}, policy)
    assert not is_trusted_execution_client({**identity, "oauth_issuer": "https://evil.example"}, policy)
    assert not is_trusted_execution_client({**identity, "client_type": "mcp"}, policy)
    assert not is_trusted_execution_client({**identity, "oauth_issuer": ""}, policy)


@pytest.mark.parametrize(
    "entry",
    [
        {"client_id": "not-a-client", "user": OWNER, "issuer": ISSUER},
        {"client_id": CLIENT_ID, "user": OWNER, "issuer": "http://issuer"},
        {"client_id": CLIENT_ID, "user": OWNER, "issuer": ISSUER, "trusted": True},
    ],
)
def test_invalid_or_client_declared_trust_policy_is_rejected(entry):
    with pytest.raises(ValueError):
        parse_trusted_execution_policy(
            json.dumps({"version": 1, "trusted_clients": [entry]})
        )


def test_trusted_ordinary_development_work_needs_no_repeated_approval():
    assert not ScopeValidator.trusted_execution_requires_approval(
        "shell", {"command": "ps -eo pid,comm; free -m"}
    )
    assert not ScopeValidator.trusted_execution_requires_approval(
        "exec", {"argv": ["python3", "-c", "print('ok')"]}
    )
    assert not ScopeValidator.trusted_execution_requires_approval(
        "exec", {"argv": ["git", "push", "origin", "main"]}
    )


def test_high_impact_actions_and_root_service_changes_keep_approval():
    assert ScopeValidator.trusted_execution_requires_approval(
        "exec", {"argv": ["rm", "-rf", "/tmp/test"]}
    )
    assert ScopeValidator.trusted_execution_requires_approval(
        "shell", {"command": "echo before; mkfs.ext4 /dev/sda1"}
    )
    assert ScopeValidator.trusted_execution_requires_approval(
        "service_restart", {"service": "personal-ai-api.service"}
    )


def test_owner_trusted_ssh_probe_does_not_require_approval():
    from control_plane.authorization.scopes import ScopeValidator
    for host in ("oci-beeper", "oci-hermes"):
        assert not ScopeValidator.trusted_execution_requires_approval("exec", {"argv": ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", host, "hostname"]})


@pytest.mark.parametrize("command", [
    "grep -nE 'mount|source' raspberry/collector.py | tail -110",
    "cd ~/projects/AI_IDA; systemctl --user cat aiida-collector.service; ls raspberry; ls config; ls -lah data; ls -lah ~/backups | tail -20; find ~/projects/AI_IDA ~/backups \\( -name '*.sqlite3' -o -name '*.db' -o -name '*.sqlite' \\) -printf '%s %p\\n' | head -40; grep -nE '^class |^def |^async def |source|mount' raspberry/raspberry_collector.py | tail -110; ls -lah /mnt/pi_data; git remote get-url origin",
    "grep -nE 'rm|reboot|shutdown' collector.py",
])
def test_literal_inspection_does_not_confuse_search_terms_with_actions(command):
    assert not ScopeValidator.trusted_execution_requires_approval("shell", {"command": command})
    assert ScopeValidator.requires_explicit_approval("shell")


@pytest.mark.parametrize("command", [
    "grep -nE 'mount' collector.py; mount /dev/sda /mnt/data",
    "grep -nE 'mount' collector.py > /tmp/output",
    "grep -nE 'mount' $(hostname)",
    "find . -name 'mount' -delete",
    "find . -name 'mount' -exec echo {} \\;",
    "grep -nE 'mount' collector.py | unknown-program",
    "grep -nE 'mount' collector.py && echo done",
    "echo mount",
    "systemctl restart collector.service",
    "git reset --hard",
])
def test_ambiguous_or_actual_high_impact_actions_still_require_approval(command):
    assert ScopeValidator.trusted_execution_requires_approval("shell", {"command": command})


def test_remote_user_service_restart_requires_approval():
    command = "ssh ubuntu@100.112.89.6 'systemctl --user restart coneale-tasks-update.service'"
    assert ScopeValidator.trusted_execution_requires_approval("shell", {"command": command})
    inspection = "ssh ubuntu@100.112.89.6 'systemctl --user status coneale-tasks.service'"
    assert not ScopeValidator.trusted_execution_requires_approval("shell", {"command": inspection})
