import json
import sys
import time
from pathlib import Path
from statistics import mean

from morio.config import setting
from morio.content import REFUSAL


def score(case: dict, paths: list[str], result: str) -> dict:
    target = case["path"]
    if target is None:
        return {"refusal": int(result == REFUSAL)}
    rank = paths.index(target) + 1 if target in paths else 0
    return {
        "recall": int(bool(rank)),
        "mrr": 1 / rank if rank else 0,
        "citation": int(
            bool(rank)
            and result == f"{case['expected']} [{rank}]"
            and case["expected"]
            in (Path("docs/sample") / target).read_text().splitlines()
        ),
    }


def run() -> int:
    import httpx
    import jwt

    scores = []
    with httpx.Client(timeout=90) as client:
        for line in Path("evals/golden.jsonl").read_text().splitlines():
            case = json.loads(line)
            token = jwt.encode(
                {
                    "sub": "morio-eval",
                    "role": case["role"],
                    "iss": "morio",
                    "aud": "morio",
                    "exp": int(time.time()) + 120,
                },
                setting("JWT_SECRET"),
                algorithm="HS256",
            )
            r = client.post(
                setting("EVAL_URL", "http://localhost:8000/chat"),
                headers={"Authorization": "Bearer " + token},
                json={"question": case["question"]},
            )
            r.raise_for_status()
            result = ""
            paths = []
            for block in r.text.strip().split("\n\n"):
                name, data = block.split("\ndata: ")
                value = json.loads(data)
                if name == "event: sources":
                    paths = [d["path"] for d in value]
                if name == "event: token":
                    result += value
                if name == "event: error":
                    raise RuntimeError(case["question"])
            scores.append(score(case, paths, result))
    thresholds = {"recall": 0.85, "mrr": 0.75, "refusal": 1.0, "citation": 0.8}
    metrics = {k: mean(s[k] for s in scores if k in s) for k in thresholds}
    print(json.dumps(metrics))
    return int(
        any(
            metrics[k] < float(setting("MIN_" + k.upper(), str(v)))
            for k, v in thresholds.items()
        )
    )


if __name__ == "__main__":
    sys.exit(run())
