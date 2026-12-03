"""
Check a running vr-lab-proxy from the outside, the way a headset would.

Free checks (no API credit):
  - /health answers and reports the model and whether voice input is on
  - /chat and /transcribe refuse a wrong token

With --spend, also two real Claude calls (a few cents at most):
  - a plain question gets a text answer
  - a spawn_object round trip: Claude asks for the tool, gets a tool_result, and finishes

Run from vr-lab-proxy while the proxy is running:
    .venv\\Scripts\\python tests\\live_check.py
    .venv\\Scripts\\python tests\\live_check.py --spend
    .venv\\Scripts\\python tests\\live_check.py --url http://<proxy computer's IP>:8000   (another computer's proxy)

The token comes from .env (PROXY_TOKEN) and is never printed. Exit code 0 means every check passed.
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

from dotenv import load_dotenv

SPAWN_TOOL = {
    "name": "spawn_object",
    "description": "Create a physics object in the lab.",
    "input_schema": {
        "type": "object",
        "properties": {
            "type": {"type": "string", "enum": ["ball", "block", "pendulum", "ramp"]},
            "height_m": {"type": "number"},
        },
        "required": ["type"],
    },
}
SYSTEM = "You are a lab assistant in a VR physics lab. Use tools to set up experiments. Keep replies to one sentence."

failures = 0


def request(url, method="GET", body=None, token=None, raw=None, timeout=90):
    """Return (status, parsed JSON or text). Never raises for HTTP errors."""
    headers = {}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    if raw is not None:
        data = raw
    if token is not None:
        headers["X-Proxy-Token"] = token
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            status, text = r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        status, text = e.code, e.read().decode()
    try:
        return status, json.loads(text)
    except ValueError:
        return status, text


def check(name, ok, detail=""):
    global failures
    print(f"{'PASS' if ok else 'FAIL'}  {name}{f'  ({detail})' if detail else ''}")
    if not ok:
        failures += 1
    return ok


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", default="http://localhost:8000", help="proxy address (default %(default)s)")
    parser.add_argument("--spend", action="store_true", help="also make two real Claude calls (uses API credit)")
    args = parser.parse_args()
    base = args.url.rstrip("/")

    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
    token = os.environ.get("PROXY_TOKEN", "")
    if not token:
        print("No PROXY_TOKEN found in vr-lab-proxy/.env.")
        return 2

    print(f"Checking {base}\n")
    try:
        status, health = request(f"{base}/health", timeout=10)
    except (urllib.error.URLError, OSError) as e:
        check("proxy is reachable", False, f"{e}. Is it running, and is the address right?")
        return 1
    if check("/health answers", status == 200 and isinstance(health, dict) and health.get("ok") is True,
             f"HTTP {status}"):
        print(f"      model: {health.get('model')}, voice input: {'on' if health.get('voice') else 'off'}")

    status, _ = request(f"{base}/chat", "POST", {"messages": [{"role": "user", "content": "hi"}]}, token="wrong-token")
    check("/chat refuses a wrong token", status == 401, f"HTTP {status}")
    status, _ = request(f"{base}/transcribe", "POST", raw=b"RIFF", token="wrong-token")
    check("/transcribe refuses a wrong token", status == 401, f"HTTP {status}")

    if not args.spend:
        print("\nSkipped the Claude calls. Add --spend to run them (uses a little API credit).")
        return 1 if failures else 0

    print()
    status, reply = request(f"{base}/chat", "POST", token=token, body={
        "system": SYSTEM, "messages": [{"role": "user", "content": "Say hello in five words."}]})
    if check("plain question gets an answer", status == 200 and isinstance(reply, dict) and
             reply.get("stop_reason") == "end_turn", f"HTTP {status}" if status != 200 else ""):
        text = " ".join(b["text"] for b in reply["content"] if b.get("type") == "text")
        print(f"      Claude: {text}")
    elif isinstance(reply, dict) and "detail" in reply:
        print(f"      proxy said: {reply['detail']}")

    messages = [{"role": "user", "content": "Drop a ball from 2 meters."}]
    status, first = request(f"{base}/chat", "POST", token=token,
                            body={"system": SYSTEM, "tools": [SPAWN_TOOL], "messages": messages})
    uses = [b for b in first.get("content", []) if b.get("type") == "tool_use"] if isinstance(first, dict) else []
    if not check("Claude asks to run spawn_object", status == 200 and any(u["name"] == "spawn_object" for u in uses),
                 f"HTTP {status}, stop_reason {first.get('stop_reason') if isinstance(first, dict) else '?'}"):
        return 1
    for u in uses:
        print(f"      tool_use: {u['name']} {json.dumps(u['input'])}")
    messages += [
        {"role": "assistant", "content": first["content"]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": u["id"], "content": "Spawned a ball at 2.0 m."}
                                     for u in uses]},
    ]
    status, second = request(f"{base}/chat", "POST", token=token,
                             body={"system": SYSTEM, "tools": [SPAWN_TOOL], "messages": messages})
    if check("Claude finishes after the tool result", status == 200 and isinstance(second, dict) and
             second.get("stop_reason") == "end_turn", f"HTTP {status}"):
        text = " ".join(b["text"] for b in second["content"] if b.get("type") == "text")
        print(f"      Claude: {text}")

    print()
    print("All checks passed." if not failures else f"{failures} check(s) failed.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
