import asyncio
import threading

import boto3

from app.config import settings

_client = None
_client_lock = threading.Lock()


def _get_client():
    global _client
    if _client is None:
        with _client_lock:
            if _client is None:
                _client = boto3.client(
                    "s3",
                    endpoint_url=settings.r2_endpoint_url,
                    aws_access_key_id=settings.R2_ACCESS_KEY_ID,
                    aws_secret_access_key=settings.R2_SECRET_ACCESS_KEY,
                    region_name="auto",
                )
    return _client


def upload_image(key: str, data: bytes, content_type: str = "image/webp") -> str:
    """Upload bytes to R2, return the key."""
    _get_client().put_object(
        Bucket=settings.R2_BUCKET_NAME,
        Key=key,
        Body=data,
        ContentType=content_type,
    )
    return key


async def upload_image_async(key: str, data: bytes, content_type: str = "image/webp") -> str:
    """Non-blocking R2 upload — runs boto3 in a thread pool."""
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(None, upload_image, key, data, content_type)
    return key


async def delete_image_async(key: str) -> None:
    """Non-blocking single-object delete — runs boto3 in a thread pool."""
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(
        None,
        lambda: _get_client().delete_object(Bucket=settings.R2_BUCKET_NAME, Key=key),
    )


def delete_folder_images(folder_id: str) -> None:
    """Delete all objects with prefix folders/{folder_id}/."""
    client = _get_client()
    prefix = f"folders/{folder_id}/"
    paginator = client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=settings.R2_BUCKET_NAME, Prefix=prefix):
        objects = page.get("Contents", [])
        if objects:
            client.delete_objects(
                Bucket=settings.R2_BUCKET_NAME,
                Delete={"Objects": [{"Key": obj["Key"]} for obj in objects]},
            )
