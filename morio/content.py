import re

from morio.guardrails import guard

REFUSAL = "I couldn't find this in the company documents."


def chunks(text: str) -> list[str]:
    title = ""
    result = []
    for part in re.split(r"(?m)(^#{1,6} .+$)", text.replace("\r\n", "\n")):
        if part.startswith("#"):
            title = part[:200]
        elif part.strip():
            result.extend(
                title + "\n" + part[i : i + 1600].strip()
                for i in range(0, len(part), 1600)
                if part[i : i + 1600].strip()
            )
    return result


CITATION = re.compile(r"\[([1-9][0-9]{0,5})\]")


def normalize_citations(text: str) -> str:
    """Canonicalize paired numeric markers without repairing malformed references."""
    return re.sub(r"【([1-9][0-9]{0,5})】", r"[\1]", text)


def citations(raw: str, count: int) -> list[int]:
    raw = normalize_citations(raw)
    refs = [int(n) for n in CITATION.findall(raw)]
    plain = CITATION.sub("", raw).replace("[redacted]", "")
    if any(c in plain for c in "[]【】") or any(n > count for n in refs):
        return []
    return refs


def answer(raw: str, docs: list[dict]) -> str:
    text = normalize_citations(raw.strip())
    refs = citations(text, len(docs))
    if not refs or guard(text):
        return REFUSAL
    plain = CITATION.sub("", text).strip()
    if plain in ("NONE", REFUSAL) or not re.search(r"\w", plain):
        return REFUSAL
    for n in refs:
        body = docs[n - 1]["body"]
        # Mixed-trust input can only support an intact, safe line.
        if guard(body) and plain not in [
            line for line in body.splitlines()[1:] if not guard(line)
        ]:
            return REFUSAL
    return text
