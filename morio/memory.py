import json


def validate(history: list[dict]) -> list[dict]:
    for item in history:
        if (
            set(item) != {"role", "content"}
            or item["role"] not in ("user", "assistant")
            or not isinstance(item["content"], str)
        ):
            raise ValueError
    return history


def roll(summary: str, history: list[dict]) -> tuple[str, str]:
    validate(history)
    for item in history[:-10]:
        summary = (summary + "\n" + item["role"] + ": " + item["content"][:120])[-1200:]
    return summary, json.dumps(history[-10:])
