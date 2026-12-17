import argparse
import json
import re
import sys
import time
import uuid
from functools import cache
from pathlib import Path

from morio.config import setting
from morio.content import CITATION, REFUSAL, chunks, citations, normalize_citations


@cache
def sample_chunks() -> dict[str, str]:
    # The sample corpus has one chunk per file. Never infer a specific
    # retrieved passage from a multi-chunk file or open a server-supplied path.
    corpus = {}
    for file in Path("docs/sample").glob("*.md"):
        parts = chunks(file.read_text().split("\n", 1)[1])
        if len(parts) == 1:
            corpus[file.name] = parts[0].casefold()
    return corpus


def score(case: dict, paths: list[str], result: str) -> dict:
    target = case["path"]
    if target is None:
        return {key: int(result == REFUSAL) for key in THRESHOLDS}
    result = normalize_citations(result)
    refs = citations(result, len(paths))
    cited = [paths[n - 1] for n in refs]
    expected = case["expected"].casefold().rstrip(".")
    relevant = [
        path
        for path in cited
        if path == target or expected in sample_chunks().get(path, "").rstrip(".")
    ]
    precision = len(relevant) / len(cited) if cited else 0
    # One expected source/fact per golden case, regardless of repeated citations.
    recall = int(bool(relevant))
    rank = paths.index(target) + 1 if target in paths else 0
    fact = case["expected"].split(" is ", 1)[-1].rstrip(".").lower()
    plain = " ".join(CITATION.sub("", result).lower().split())
    supported = (
        recall
        and re.search(r"\b" + re.escape(fact) + r"\b", plain)
        and not re.search(r"\b(?:not|never|no)\b", plain)
        and set(re.findall(r"\d+", plain)) <= set(re.findall(r"\d+", fact))
    )
    return {
        "refusal": int(result != REFUSAL),
        "faithfulness": int(bool(supported)),
        "recall": int(bool(rank)),
        "mrr": 1 / rank if rank else 0,
        "citation_precision": precision,
        "citation_recall": recall,
        # Combined correctness for callers of score(), independent of wording.
        "citation": int(precision == 1 and bool(supported)),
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
            raise ValueError(f"SSE error: {value}")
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
        {"id": i, **json.loads(line)}
        for i, line in enumerate(Path("evals/golden.jsonl").read_text().splitlines(), 1)
    ]
    if args.limit and args.limit < len(cases):
        # Include a negative case even in a small smoke test.
        subset = cases[: args.limit]
        if args.limit > 1 and all(case["path"] for case in subset):
            subset[-1] = next(c for c in cases if not c["path"])
        cases = subset
    scores = {}
    failures = {}
    limited = []
    rate_events = 0
    owner = str(uuid.uuid4())
    with httpx.Client(timeout=90) as client:
        for position, case in enumerate(cases):
            i = case["id"]
            if position:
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
                    scores[i] = score(case, paths[:5], result)
                except RateLimited:
                    rate_events += 1
                    if attempt == args.retries:
                        limited.append(i)
                        failures[i] = "rate limit exhausted"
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
                    cause = type(exc).__name__
                    if isinstance(exc, httpx.HTTPStatusError):
                        cause += f" HTTP {exc.response.status_code}"
                    elif isinstance(exc, ValueError):
                        cause += f": {exc}"
                    failures[i] = cause
                    break
                break
    report = summarize(scores, failures, rate_events, limited)
    print(json.dumps(report))
    return int(bool(failures) or any(not m["pass"] for m in report["metrics"].values()))


THRESHOLDS = {
    "recall": 0.85,
    "mrr": 0.75,
    "refusal": 1.0,
    "citation_precision": 1.0,
    "citation_recall": 1.0,
    "faithfulness": 1.0,
}


def summarize(
    scores: dict[int, dict],
    errors: dict[int, str],
    rate_events: int,
    limited: list[int],
) -> dict:
    total = len(scores) + len(errors)
    metrics = {}
    failed = {i: [cause] for i, cause in errors.items()}
    for key, default in THRESHOLDS.items():
        threshold = float(setting("MIN_" + key.upper(), str(default)))
        value = sum(row[key] for row in scores.values()) / total
        metrics[key] = {
            "value": value,
            "threshold": threshold,
            "n": total,
            "pass": value >= threshold,
        }
        for i, row in scores.items():
            if row[key] < 1:
                failed.setdefault(i, []).append(key)
    return {
        "requested": total,
        "completed": len(scores),
        "rate_events": rate_events,
        "rate_limited": limited,
        "errors": errors,
        "failed_cases": failed,
        "metrics": metrics,
    }


if __name__ == "__main__":
    sys.exit(run())
