import importlib.util
from pathlib import Path
import json
import subprocess
import sys
import pytest
from deployment.clients.beeper_credential import cached_token_status, issuer_matches_oracle, remove_matching_env_value

path = Path(__file__).resolve().parents[2] / "deployment/clients/integration-env.py"
spec = importlib.util.spec_from_file_location("integration_env", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

def test_administrative_script_starts_outside_repository_root(tmp_path):
    result = subprocess.run(
        [sys.executable, str(path), "--help"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert "integration" in result.stdout
    assert "ModuleNotFoundError" not in result.stderr

def test_dotenv_and_preserve_unrelated_lines():
    assert module.dotenv_value('OTHER=ok\nexport MCP_BOX_API_KEY="synthetic-key" # note\n', "MCP_BOX_API_KEY") == "synthetic-key"
    assert module.replace_entry("# keep\nOTHER=value\nPAI_BOX_MCP_TOKEN=old\n", "PAI_BOX_MCP_TOKEN", "new") == "# keep\nOTHER=value\nPAI_BOX_MCP_TOKEN=new\n"
    with pytest.raises(ValueError):
        module.replace_entry("A=1\nA=2\n", "A", "new")
    with pytest.raises(ValueError):
        module.dotenv_value("A=one\nA=two\n", "A")

def test_optional_beeper_expiry(tmp_path):
    directory = tmp_path / ".hermes-pi/mcp-tokens"
    directory.mkdir(parents=True)
    file = directory / "beeper.json"
    file.write_text(json.dumps({"access_token":"synthetic-token", "expires_at":9999, "hermes_issuer":"http://127.0.0.1:23374"}))
    assert module.read_token(tmp_path, "beeper", 1000) == "synthetic-token"
    with pytest.raises(ValueError):
        module.read_token(tmp_path, "beeper", 9999)
    file.write_text(json.dumps({"access_token":"synthetic-token"}))
    with pytest.raises(ValueError):
        module.read_token(tmp_path, "beeper", 1000)

def test_beeper_cache_must_match_oracle_issuer_and_preserves_foreign_tokens():
    assert issuer_matches_oracle("http://127.0.0.1:23374")
    assert issuer_matches_oracle("http://127.0.0.1:23374/")
    assert not issuer_matches_oracle("http://127.0.0.1:23373")
    assert not issuer_matches_oracle("http://10.0.1.212:23374")
    token, status = cached_token_status({"access_token":"fixture", "expires_at":9999, "hermes_issuer":"http://127.0.0.1:23373"}, 1000)
    assert (token, status) == ("fixture", "issuer_mismatch")
    text="OTHER=keep\nPAI_BEEPER_MCP_TOKEN=fixture\nPAI_BEEPER_MCP_TOKEN=distinct-oracle-token\n"
    assert remove_matching_env_value(text,"PAI_BEEPER_MCP_TOKEN","fixture") == "OTHER=keep\nPAI_BEEPER_MCP_TOKEN=distinct-oracle-token\n"
