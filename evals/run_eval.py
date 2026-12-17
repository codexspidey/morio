import argparse
import json
import re
import sys
import time
import uuid
from pathlib import Path
from statistics import mean

from morio.config import setting
from morio.content import CITATION, REFUSAL, citations


def score(case: dict, paths: list[str], result: str) -> dict:
    target = case["path"]
    if target is None:
        return {"refusal": int(result == REFUSAL)}
    rank = paths.index(target) + 1 if target in paths else 0
    fact = case["expected"].split(" is ", 1)[-1].rstrip(".").lower()
    plain = CITATION.sub("", result).lower()
    supported = (
        rank in citations(result, len(paths))
        and re.search(r"\b" + re.escape(fact) + r"\b", plain)
        and not re.search(r"\b(?:not|never|no)\b", plain)
        and set(re.findall(r"\d+", plain)) <= set(re.findall(r"\d+", fact))
    )
    return {
        "faithfulness": int(bool(supported)),
        "recall": int(bool(rank)),
        "mrr": 1 / rank if rank else 0,
        "citation": int(
            bool(rank)
            and result == f"{case['expected']} [{rank}]"
            and case["expected"]
            in (Path("docs/sample") / target).read_text().splitlines()
        ),
    }


class RateLimited(Exception):
    pass


def parse(text: str) -> tuple[list[str], str]:
    result = ""
    paths = []
    done = False
    for block in text.strip().split("\n\n"):
        name, data = block.split("\ndata: ", 1)
        value = json.loads(data)
        if name == "event: sources":
            paths = [d["path"] for d in value]
        elif name == "event: token":
            result += value
        elif name == "event: error":
            if value == "rate_limit":
                raise RateLimited
            raise ValueError("SSE error")
        elif name == "event: done":
            done = True
    if not done or not result:
        raise ValueError("Incomplete stream")
    return paths, result


def run() -> int:
    import httpx
    import jwt

    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int)
    parser.add_argument("--delay", type=float, default=4)
    parser.add_argument("--retries", type=int, default=3)
    args = parser.parse_args()
    if (
        args.delay < 0
        or args.retries < 0
        or (args.limit is not None and args.limit < 1)
    ):
        parser.error("Invalid limit, delay or retry count")
    cases = [
        json.loads(line) for line in Path("evals/golden.jsonl").read_text().splitlines()
    ]
    if args.limit and args.limit < len(cases):
        # Include a negative case even in a small smoke test.
        subset = cases[: args.limit]
        if args.limit > 1 and all(case["path"] for case in subset):
            subset[-1] = next(c for c in cases if not c["path"])
        cases = subset
    scores = []
    failures = []
    limited = []
    rate_events = 0
    owner = str(uuid.uuid4())
    with httpx.Client(timeout=90) as client:
        for i, case in enumerate(cases, 1):
            if i > 1:
                time.sleep(args.delay)
            for attempt in range(args.retries + 1):
                token = jwt.encode(
                    {
                        "sub": owner,
                        "role": case["role"],
                        "iss": "morio",
                        "aud": "morio",
                        "exp": int(time.time()) + 120,
                    },
                    setting("JWT_SECRET"),
                    algorithm="HS256",
                )
                try:
                    response = client.post(
                        setting("EVAL_URL", "http://localhost:8000/chat"),
                        headers={"Authorization": "Bearer " + token},
                        json={"question": case["question"]},
                    )
                    if response.status_code == 429:
                        raise RateLimited
                    response.raise_for_status()
                    paths, result = parse(response.text)
                except RateLimited:
                    rate_events += 1
                    if attempt == args.retries:
                        limited.append(i)
                        break
                    retry = response.headers.get("retry-after", "")
                    time.sleep(
                        max(
                            args.delay,
                            5 * 2**attempt,
                            int(retry) if retry.isdecimal() else 0,
                        )
                    )
                    continue
                except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
                    failures.append([i, type(exc).__name__])
                    break
                scores.append(score(case, paths[:5], result))
                break
    defaults = {
        "recall": 0.85,
        "mrr": 0.75,
        "refusal": 1.0,
        "citation": 0.8,
        "faithfulness": 0.8,
    }
    metrics = {}
    for key, default in defaults.items():
        threshold = float(setting("MIN_" + key.upper(), str(default)))
        values = [s[key] for s in scores if key in s]
        value = mean(values) if values else None
        metrics[key] = {
            "value": value,
            "threshold": threshold,
            "n": len(values),
            "pass": value >= threshold if values else None,
        }
    print(
        json.dumps(
            {
                "requested": len(cases),
                "scored": len(scores),
                "rate_events": rate_events,
                "rate_limited": limited,
                "errors": failures,
                "metrics": metrics,
            }
        )
    )
    return int(
        bool(failures or limited)
        or any(m["pass"] is not True for m in metrics.values())
    )


if __name__ == "__main__":
    sys.exit(run())
