"""Tiny LLM wrapper for the TechGear VN Helpdesk Agent.

Default: OFFLINE. Passes a `fake` function that plays the model with fixed rules,
so demos run deterministically without an API key or network.

Real model (optional): add `--real` to any command (or set DEMO_REAL=1).
Keys are read from `.env` (in `my_agent/` or parent directory):
    OPENROUTER_API_KEY=sk-or-...     # or OPENAI_API_KEY=...
    DEMO_MODEL=openai/gpt-4o-mini
"""
import json
import os
import sys
from pathlib import Path


def _load_env(paths=None):
    """Tiny .env reader (KEY=VALUE per line), so no extra dependency is needed."""
    if paths is None:
        here = Path(__file__).resolve().parent
        paths = [here / ".env", here.parent / ".env"]
    for path in paths:
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"'))


_load_env()
if "--real" in sys.argv:
    sys.argv.remove("--real")
    os.environ["DEMO_REAL"] = "1"
REAL = os.environ.get("DEMO_REAL") == "1"
MODEL = os.environ.get("DEMO_MODEL", "openai/gpt-4o-mini")


def _client():
    from openai import OpenAI

    key = os.environ.get("OPENROUTER_API_KEY")
    if key:
        return OpenAI(
            api_key=key,
            base_url=os.environ.get("OPENAI_BASE_URL", "https://openrouter.ai/api/v1"),
        )
    return OpenAI(base_url=os.environ.get("OPENAI_BASE_URL"))


def mode():
    return f"REAL model: {MODEL}" if REAL else "OFFLINE fake model"


def tool_schema(name, description, properties, required=None):
    """Build an OpenAI-style tool definition."""
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required if required is not None else list(properties),
            },
        },
    }


def chat(messages, tools=None, fake=None, json_schema=None):
    """Send messages to the model (fake by default) and return a normalized reply."""
    if not REAL:
        if fake is None:
            raise ValueError("Offline mode requires a `fake` handler.")
        return fake(messages, tools)
    kw = {"model": MODEL, "messages": messages, "temperature": 0}
    if tools:
        kw["tools"] = tools
    if json_schema:
        kw["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "out", "schema": json_schema},
        }
    msg = _client().chat.completions.create(**kw).choices[0].message
    calls = [
        {"id": c.id, "name": c.function.name, "args": json.loads(c.function.arguments or "{}")}
        for c in (msg.tool_calls or [])
    ]
    return {"content": msg.content, "tool_calls": calls}


def assistant_msg(reply):
    """Convert a reply back into a message we can append to the history."""
    m = {"role": "assistant", "content": reply["content"]}
    if reply["tool_calls"]:
        m["tool_calls"] = [
            {
                "id": c["id"],
                "type": "function",
                "function": {"name": c["name"], "arguments": json.dumps(c["args"])},
            }
            for c in reply["tool_calls"]
        ]
    return m


def tool_msg(call_id, result):
    return {"role": "tool", "tool_call_id": call_id, "content": json.dumps(result, ensure_ascii=False)}


def last_user(messages):
    return next(m["content"] for m in reversed(messages) if m["role"] == "user")


def tool_results(messages):
    """All tool results seen so far, as parsed JSON."""
    return [json.loads(m["content"]) for m in messages if m["role"] == "tool"]
