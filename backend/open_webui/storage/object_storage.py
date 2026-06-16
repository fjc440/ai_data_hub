"""Generic object-storage abstraction for the `/api/v1/object-storage` upload API.

This is intentionally separate from `open_webui/storage/provider.py`:
- `provider.py` is OpenWebUI's internal file storage (single global bucket,
  bound to the DB `FileModel`).
- This module is a general-purpose, multi-bucket uploader selected at request
  time by a business enum, returning a permanent public download URL.

Only the Aliyun OSS provider is implemented. XCloud and Local S3 are reserved
(they raise NotImplementedError) so the platform can be switched via config
without changing call sites.

Buckets are public-read, so the download URL is a permanent, unsigned public
URL (no expiry) rather than a time-limited presigned URL.
"""

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import BinaryIO

from open_webui.config import (
    OBJECT_STORAGE_PROVIDER,
    ALIYUN_OSS_ENDPOINT,
    ALIYUN_OSS_ACCESS_KEY_ID,
    ALIYUN_OSS_ACCESS_KEY_SECRET,
)

log = logging.getLogger(__name__)


@dataclass
class UploadResult:
    """Result of a successful object-storage upload."""

    bucket: str
    object_key: str
    size: int


class ObjectStorageProvider(ABC):
    """A pluggable object-storage backend.

    Implementations only move bytes to a (bucket, object_key); they never decide
    which bucket to use. Bucket selection happens in the router from the business
    enum, keeping the platform abstraction free of business routing.
    """

    #: Scheme used to build the logical `uri` (e.g. 'oss' -> oss://bucket/key).
    uri_scheme: str = 'object'

    @abstractmethod
    def upload(self, file: BinaryIO, bucket: str, object_key: str, content_type: str) -> UploadResult:
        """Stream `file` to `bucket/object_key`. Returns the byte count actually written."""
        raise NotImplementedError

    @abstractmethod
    def generate_public_url(self, bucket: str, object_key: str) -> str:
        """Return a permanent, public URL that grants anonymous GET access to the object.

        Buckets are public-read, so this URL never expires and is not signed.
        """
        raise NotImplementedError

    def build_uri(self, bucket: str, object_key: str) -> str:
        """Logical identifier for the object, e.g. oss://bucket/key. Not browser-openable."""
        return f'{self.uri_scheme}://{bucket}/{object_key}'


class AliyunOSSProvider(ObjectStorageProvider):
    """Aliyun OSS implementation backed by the `oss2` SDK.

    A single (endpoint, credentials) pair serves every bucket; an `oss2.Bucket`
    handle is created per bucket on demand and cached, since the upload API may
    target different buckets (lenovo-novadata-prod / lenovo-sales-agent) across
    requests.
    """

    uri_scheme = 'oss'

    def __init__(self):
        if not (ALIYUN_OSS_ENDPOINT and ALIYUN_OSS_ACCESS_KEY_ID and ALIYUN_OSS_ACCESS_KEY_SECRET):
            raise RuntimeError(
                'Aliyun OSS is not configured: set ALIYUN_OSS_ENDPOINT, '
                'ALIYUN_OSS_ACCESS_KEY_ID and ALIYUN_OSS_ACCESS_KEY_SECRET.'
            )

        # Imported lazily so the rest of the app (and tests for other providers)
        # do not hard-require oss2 to be installed.
        import oss2

        self._oss2 = oss2
        self._auth = oss2.Auth(ALIYUN_OSS_ACCESS_KEY_ID, ALIYUN_OSS_ACCESS_KEY_SECRET)
        self._endpoint = ALIYUN_OSS_ENDPOINT
        self._buckets: dict[str, object] = {}

    def _bucket(self, bucket: str):
        handle = self._buckets.get(bucket)
        if handle is None:
            handle = self._oss2.Bucket(self._auth, self._endpoint, bucket)
            self._buckets[bucket] = handle
        return handle

    def upload(self, file: BinaryIO, bucket: str, object_key: str, content_type: str) -> UploadResult:
        headers = {'Content-Type': content_type} if content_type else None
        try:
            result = self._bucket(bucket).put_object(object_key, file, headers=headers)
        except Exception as e:
            # Caller maps this to a generic 500; full detail stays in the log only.
            log.exception(f'Aliyun OSS upload failed for {bucket}/{object_key}: {e}')
            raise

        # Prefer the server-confirmed length; fall back to the stream position.
        size = getattr(result, 'content_length', None)
        if size is None:
            size = getattr(file, 'tell', lambda: 0)()
        return UploadResult(bucket=bucket, object_key=object_key, size=int(size or 0))

    def generate_public_url(self, bucket: str, object_key: str) -> str:
        """Build the permanent virtual-hosted public URL for a public-read bucket.

        Form: https://{bucket}.{host}/{object_key}, where {host} is the endpoint
        with any scheme stripped (e.g. 'oss-cn-hangzhou.aliyuncs.com'). Object
        keys are already restricted to URL-safe chars by the router, so the path
        is used as-is. No signing / no expiry.
        """
        host = self._endpoint.split('://', 1)[-1].strip('/')
        return f'https://{bucket}.{host}/{object_key}'


class XCloudProvider(ObjectStorageProvider):
    """Reserved: Lenovo XCloud. Not implemented yet."""

    uri_scheme = 'xcloud'

    def __init__(self):
        raise NotImplementedError('XCloud object-storage provider is not implemented yet.')

    def upload(self, file: BinaryIO, bucket: str, object_key: str, content_type: str) -> UploadResult:
        raise NotImplementedError('XCloud object-storage provider is not implemented yet.')

    def generate_public_url(self, bucket: str, object_key: str) -> str:
        raise NotImplementedError('XCloud object-storage provider is not implemented yet.')


class LocalS3Provider(ObjectStorageProvider):
    """Reserved: Local S3-compatible system. Not implemented yet."""

    uri_scheme = 's3'

    def __init__(self):
        raise NotImplementedError('Local S3 object-storage provider is not implemented yet.')

    def upload(self, file: BinaryIO, bucket: str, object_key: str, content_type: str) -> UploadResult:
        raise NotImplementedError('Local S3 object-storage provider is not implemented yet.')

    def generate_public_url(self, bucket: str, object_key: str) -> str:
        raise NotImplementedError('Local S3 object-storage provider is not implemented yet.')


def get_object_storage_provider(provider: str = OBJECT_STORAGE_PROVIDER) -> ObjectStorageProvider:
    """Instantiate the configured object-storage provider.

    Raises NotImplementedError for reserved providers (xcloud / local_s3), which
    the router maps to HTTP 501.
    """
    if provider == 'aliyun':
        return AliyunOSSProvider()
    elif provider == 'xcloud':
        return XCloudProvider()
    elif provider == 'local_s3':
        return LocalS3Provider()
    else:
        raise RuntimeError(f'Unsupported object storage provider: {provider}')
