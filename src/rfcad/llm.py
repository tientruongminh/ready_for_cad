"""One structured call to the local Claude Code CLI: no tools, no project settings, no saved session."""
import json
import subprocess

from .calc import DesignError


def ask(prompt, schema, meta=None):
    """`meta`, when given, is filled with the model name, cost and time of the call."""
    cmd = ["claude", "-p", "--tools", "", "--setting-sources", "", "--strict-mcp-config", "--no-session-persistence",
           "--output-format", "json", "--json-schema", json.dumps(schema)]
    try:
        p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=120)
    except FileNotFoundError as e:
        raise DesignError("Claude CLI not found on this machine") from e
    except subprocess.TimeoutExpired as e:
        raise DesignError("Claude did not answer within 120 seconds") from e
    try:
        d = json.loads(p.stdout)
    except ValueError:
        d = {}
    if p.returncode or d.get("is_error") or not isinstance(d.get("structured_output"), dict):
        raise DesignError(f"Claude CLI error: {str(d.get('result') or p.stderr or p.stdout).strip()[:300]}")
    if meta is not None:
        meta.update(model=max(d.get("modelUsage") or {"?": {}}, key=lambda m: d["modelUsage"][m].get("outputTokens", 0)) if d.get("modelUsage") else None,
                    cost_usd=d.get("total_cost_usd"), seconds=round(d.get("duration_ms", 0) / 1000, 1))
    return d["structured_output"]


def obj(**props):
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}
