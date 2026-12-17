"""One structured call to the local Claude Code CLI: no tools, no project settings, no saved session."""
import json
import subprocess

from .calc import DesignError


def ask(prompt, schema):
    cmd = ["claude", "-p", "--tools", "", "--setting-sources", "", "--strict-mcp-config", "--no-session-persistence",
           "--output-format", "json", "--json-schema", json.dumps(schema)]
    try:
        p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=120)
    except FileNotFoundError as e:
        raise DesignError("không tìm thấy Claude CLI trên máy này") from e
    except subprocess.TimeoutExpired as e:
        raise DesignError("Claude không trả lời trong 120 giây") from e
    try:
        d = json.loads(p.stdout)
    except ValueError:
        d = {}
    if p.returncode or d.get("is_error") or not isinstance(d.get("structured_output"), dict):
        raise DesignError(f"Claude CLI báo lỗi: {str(d.get('result') or p.stderr or p.stdout).strip()[:300]}")
    return d["structured_output"]


def obj(**props):
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}
