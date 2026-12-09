import importlib.util
from pathlib import Path
import pytest

SPEC=importlib.util.spec_from_file_location("worker_config",Path(__file__).resolve().parents[2]/"deployment/oracle/worker-only-native-config.py")
module=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)

def test_native_worker_policy():
    before={"mcp_servers":{"personal_ai":{"url":"http://127.0.0.1:8765/mcp","headers":{"Authorization":"fixture-only"}}},"platform_toolsets":{"telegram":["hermes-telegram"],"future":["terminal"]},"agent":{"disabled_toolsets":["vision"]},"model":{"default":"fixture"}}
    updated=module.worker_config(before)
    assert updated["mcp_servers"]==before["mcp_servers"]
    assert updated["model"]==before["model"]
    assert before["platform_toolsets"]["telegram"]==["hermes-telegram"]
    for tools in updated["platform_toolsets"].values():
        assert "personal_ai" in tools
    assert "delegation" in updated["platform_toolsets"]["telegram"]
    assert all("delegation" not in tools for key, tools in updated["platform_toolsets"].items() if key != "telegram")
    assert "delegation" not in updated["agent"]["disabled_toolsets"]
    assert updated["delegation"]["auto_resume"] is True
    assert updated["delegation"]["max_iterations"] == 40
    assert updated["delegation"]["max_concurrent_children"] == 2
    assert updated["display"]["platforms"]["telegram"]["show_reasoning"] is False
    assert updated["display"]["platforms"]["telegram"]["interim_assistant_messages"] is False
    assert updated["display"]["platforms"]["telegram"]["tool_progress"] == "new"
    assert all(not (set(tools)&set(module.BLOCKED)) for tools in updated["platform_toolsets"].values())
    assert "vision" in updated["agent"]["disabled_toolsets"]
    assert set(module.BLOCKED)<=set(updated["agent"]["disabled_toolsets"])
    assert module.worker_config(updated)==updated

@pytest.mark.parametrize("config",[{},{"mcp_servers":{"personal_ai":{"enabled":False}}},{"mcp_servers":{"personal_ai":{}},"agent":{"disabled_toolsets":"bad"}}])
def test_native_worker_fails_closed(config):
    with pytest.raises(ValueError):
        module.worker_config(config)
