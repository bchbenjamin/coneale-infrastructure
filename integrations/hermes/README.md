# Hermes Agent Integration

Hermes is the agent runtime and context/memory layer on the Raspberry Pi 5. It routes inference to the isolated Layer 1 AI Gateway and uses local MCP integrations for device and messaging operations.

## Connections

- **AI Gateway**: `https://ai.bchbenjamin.in/codex/v1` for inference only. It has no device or personal-context permissions.
- **Personal AI MCP**: `http://127.0.0.1:8765/mcp` (Streamable HTTP) for Hermes on the Pi. Configure a dedicated API-issued `PAI_API_TOKEN` with only the scopes Hermes needs.
- **Beeper**: Oracle-hosted Beeper is exposed through the authenticated Oracle Personal AI MCP with separate `beeper:read` and owner-granted `beeper:write` scopes. The Pi execution worker must not connect to its obsolete local Beeper test profile.
- **Simular Box**: `https://mcp.box.simular.ai/mcp`, authenticated remote execution sandbox.
- **Pi desktop control**: preserve Hermes native Computer Use with native Wayland enabled. The upstream computer-use-linux stdio MCP can also be registered locally using command computer-use-linux and args ["mcp"]; review the resulting tool list to avoid duplicate overlapping controllers.

## Configuration

1. Copy `config.template.yaml` to `$HERMES_HOME/config.yaml`.
2. Copy `env.template` to `$HERMES_HOME/.env` and populate the AI Gateway key, a dedicated Personal AI client token, and the Box key if used.
3. Set the env file to mode `0600`.
4. Do not configure Beeper on the Pi. Oracle Beeper is the sole messaging source and is exposed through the scoped central Personal AI MCP. If that integration is unavailable, check `list_integrations` and report the upstream authorization blocker; do not start another Beeper browser OAuth or account-enrollment flow on the worker.
5. Restart the Hermes user service and verify each MCP connection independently.

Do not reuse the AI Gateway key as a Personal AI API credential. Client credentials are separate and revocable.
