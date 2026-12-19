import json
import os
from functools import lru_cache
from urllib.parse import urlsplit

PROTECTED = frozenset(
    {
        "DATABASE_URL",
        "REDIS_URL",
        "API_KEY",
        "EMBED_API_KEY",
        "FALLBACK_API_KEY",
        "ALERT_URL",
        "HR_TOKEN",
        "JIRA_TOKEN",
        "SLACK_TOKEN",
        "JWT_SECRET",
        "DB_PASSWORD",
    }
)


def production() -> bool:
    mode = os.getenv("MORIO_ENV", "development")
    if mode not in {"production", "development"}:
        raise ValueError("Invalid MORIO_ENV")
    return mode == "production"


@lru_cache(maxsize=1)
def managed_values(region: str, secret_id: str) -> dict[str, str]:
    import boto3
    from botocore.config import Config

    if not region or not secret_id:
        raise ValueError("Set MORIO_AWS_REGION and MORIO_SECRET_ID")
    client = boto3.client(
        "secretsmanager",
        region_name=region,
        config=Config(
            connect_timeout=3,
            read_timeout=5,
            retries={"total_max_attempts": 3, "mode": "standard"},
            ignore_configured_endpoint_urls=True,
        ),
    )
    result = json.loads(client.get_secret_value(SecretId=secret_id)["SecretString"])
    if not isinstance(result, dict) or any(
        key not in PROTECTED or not isinstance(value, str) or not value
        for key, value in result.items()
    ):
        raise ValueError("Invalid Morio secret fields")
    return result


def setting(key: str, default: str = "") -> str:
    if key in PROTECTED and production():
        return managed_values(setting("AWS_REGION"), setting("SECRET_ID")).get(
            key, default
        )
    return os.getenv("MORIO_" + key, default)


def redis_options() -> dict[str, object]:
    url = setting("REDIS_URL", "" if production() else "redis://localhost")
    if production():
        target = urlsplit(url)
        if (
            target.scheme != "rediss"
            or not target.hostname
            or target.query
            or target.fragment
        ):
            raise ValueError(
                "Production requires a TLS Redis URL without query options"
            )
        return {"url": url, "ssl_cert_reqs": "required", "ssl_check_hostname": True}
    return {"url": url}
