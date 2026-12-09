import importlib.util
from pathlib import Path
import yaml
import pytest
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location("native_profile",ROOT/"deployment/oracle/install-native-worker-profile.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def test_merge_idempotent():
    guide=(ROOT/"integrations/hermes/worker-routing.md").read_text()
    text=m.merge_soul("Original\nOther\n",guide)
    assert "Other" in text and text==m.merge_soul(text,guide)
    legacy="Owner\n<!-- coneale-worker-routing-v2 -->\nold routing\n<!-- /coneale-worker-routing-v2 -->\nTail"
    migrated=m.merge_soul(legacy,guide)
    assert "coneale-worker-routing-v3" in migrated
    assert "old routing" not in migrated
    assert migrated==m.merge_soul(migrated,guide)
def test_plan(tmp_path):
    p=tmp_path
    (p/"config.yaml").write_text(yaml.safe_dump({"mcp_servers":{"personal_ai":{"headers":{"Authorization":"fixture"}}},"model":{"default":"unchanged"}}))
    (p/"SOUL.md").write_text("Owner policy\n")
    files,c=m.plan(p)
    assert c["model"]["default"]=="unchanged"
    assert c["mcp_servers"]["personal_ai"]["headers"]["Authorization"]=="fixture"
    assert "personal_ai" in c["platform_toolsets"]["telegram"]
    assert "delegation" in c["platform_toolsets"]["telegram"]
    assert c["delegation"]["auto_resume"] is True
    assert c["delegation"]["max_iterations"] == 40
    assert c["delegation"]["max_concurrent_children"] == 2
    assert "wait_seconds=30" in (ROOT/"integrations/hermes/worker-routing.md").read_text()
    assert {"browser","terminal","browser_vault"}<=set(c["agent"]["disabled_toolsets"])
    assert len(files)==6 and all("scripts" not in str(f) for f in files)
    (p/"skills").symlink_to(p/"elsewhere")
    with pytest.raises(RuntimeError):m.plan(p)
