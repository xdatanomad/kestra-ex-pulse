#!/usr/bin/env python3
"""Writes mcp/claude_desktop_config.json (gitignored: it contains the Kestra credentials)
and prints the one-liner for Claude Code."""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import kapi

url = kapi.BASE + "/api/v1/main/mcp/default"
cfg = {"mcpServers": {"pulse-kestra": {
    "command": "npx",
    "args": ["-y", "mcp-remote", url, "--allow-http", "--header", "Authorization:${KESTRA_AUTH}"],
    "env": {"KESTRA_AUTH": kapi.AUTH},
}}}
out = os.path.join(kapi.ROOT, "mcp", "claude_desktop_config.json")
with open(out, "w") as f:
    json.dump(cfg, f, indent=2)
os.chmod(out, 0o600)
print(f"Wrote {out}")
print("Claude Desktop: merge it into ~/Library/Application Support/Claude/claude_desktop_config.json and restart the app.")
print("Claude Code:    claude mcp add --transport http pulse-kestra " + url + ' --header "Authorization: <see mcp/claude_desktop_config.json>"')
