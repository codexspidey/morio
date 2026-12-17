import os


def setting(key: str, default: str = "") -> str:
    return os.getenv("MORIO_" + key, default)
