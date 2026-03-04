import uuid
from datetime import UTC, datetime

import boto3
from botocore.client import BaseClient
from botocore.config import Config

from app.config import settings


def _client_kwargs() -> dict[str, str]:
    kwargs: dict[str, str] = {"region_name": settings.aws_region}
    if settings.aws_endpoint_url:
        kwargs["endpoint_url"] = settings.aws_endpoint_url
    if settings.aws_access_key_id:
        kwargs["aws_access_key_id"] = settings.aws_access_key_id
    if settings.aws_secret_access_key:
        kwargs["aws_secret_access_key"] = settings.aws_secret_access_key
    if settings.aws_session_token:
        kwargs["aws_session_token"] = settings.aws_session_token
    return kwargs


def s3_client() -> BaseClient:
    return boto3.client("s3", config=Config(signature_version="s3v4"), **_client_kwargs())


def sqs_client() -> BaseClient:
    return boto3.client("sqs", **_client_kwargs())


def build_import_s3_key(tenant_id: str, user_id: str, filename: str) -> str:
    stamp = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
    sanitized = filename.replace("/", "_").replace("..", "_")
    return f"imports/{tenant_id}/{user_id}/{stamp}-{uuid.uuid4().hex}-{sanitized}"
