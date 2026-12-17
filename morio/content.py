import re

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


def answer(raw: str, docs: list[dict]) -> str:
    for i, d in enumerate(docs, 1):
        quote = raw.strip().removesuffix(f" [{i}]")
        if (
            quote
            and raw.strip() == f"{quote} [{i}]"
            and quote in d["body"].splitlines()[1:]
        ):
            return raw.strip()
    return REFUSAL
