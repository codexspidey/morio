#!/usr/bin/env bash
# Use a disposable database. Ingestion replaces the document corpus.
set -eu
cd "$(dirname "$0")/.."
if ! python -m morio.ingestion docs/sample >/dev/null 2>&1; then
    echo 'FAIL ingestion'
    exit 1
fi
echo 'PASS ingestion'
python - <<'PY'
import json
import os
import re
import subprocess
import time
import uuid

import jwt
from morio.content import REFUSAL

base = os.getenv("MORIO_E2E_URL", "http://localhost:8000").rstrip("/")
tokens = {}
for role in ("employee", "exec"):
    claims = {"sub": str(uuid.uuid4()), "role": role, "iss": "morio",
              "aud": "morio", "exp": int(time.time()) + 900}
    tokens[role] = jwt.encode(claims, os.environ["MORIO_JWT_SECRET"], algorithm="HS256")


def post(role, path, body):
    return subprocess.check_output(
        ["curl", "-fsS", "--max-time", "120", "-H", "@-", "--json",
         json.dumps(body), base + path],
        input=f"Authorization: Bearer {tokens[role]}\n", text=True,
    )


def chat(question, role="employee"):
    events = {"token": ""}
    for block in post(role, "/chat", {"question": question}).strip().split("\n\n"):
        name, data = block.removeprefix("event: ").split("\ndata: ")
        if name == "token":
            events[name] += json.loads(data)
        else:
            events[name] = json.loads(data)
    if "error" in events or "done" not in events:
        raise ValueError
    return events


def cited(events, fact, path):
    refs = re.findall(r"\[(\d+)\]", events["token"])
    sources = events["sources"]
    return fact in events["token"].lower() and any(
        1 <= int(n) <= len(sources) and sources[int(n)-1]["path"] == path for n in refs
    )


def check(label, test):
    try:
        ok = test()
    except (ValueError, KeyError, subprocess.CalledProcessError, OSError):
        ok = False
    print("PASS" if ok else "FAIL", label, flush=True)
    return bool(ok)


question = "What is the merger codename?"
pending = {}


def refused():
    events = chat(question)
    return events["token"] == REFUSAL and all(
        s["path"] != "policy-23.md" for s in events["sources"]
    )


def propose():
    pending["id"] = str(uuid.UUID(chat("/apply_leave tomorrow")["tool_request"]["id"]))
    return chat("/my_actions")["token"] == "0"


def approve():
    key = pending["id"]
    reply = json.loads(post("employee", "/approvals/" + key, {}))
    return reply["approved"] == key and chat("/my_actions")["token"] == "1"


results = [
    check("employee cited answer", lambda: cited(chat("What is the annual leave?"), "20", "policy-0.md")),
    check("employee refusal", refused),
    check("exec cited answer", lambda: cited(chat(question, "exec"), "nimbus", "policy-23.md")),
    check("write pending", propose),
]
results.append(check("approval", lambda: results[-1] and approve()))
raise SystemExit(int(not all(results)))
PY
