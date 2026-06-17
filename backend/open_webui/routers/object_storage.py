"""Generic object-storage upload API.

POST /api/v1/object-storage/upload streams an uploaded file to an object-storage
platform (currently Aliyun OSS). The target bucket is decided server-side from a
business enum (VOC / PC / ACC) — the frontend may NOT specify the real bucket —
while the directory prefix is caller-supplied. The buckets are public-read, so
the response includes a permanent public download URL (no expiry).
"""

import logging
import os
import re
import uuid
from enum import Enum
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from pydantic import BaseModel

from open_webui.config import (
    OBJECT_STORAGE_PROVIDER,
    OBJECT_STORAGE_BUCKET_VOC,
    OBJECT_STORAGE_BUCKET_PC,
    OBJECT_STORAGE_BUCKET_ACC,
    OBJECT_STORAGE_ROOT_VOC,
    OBJECT_STORAGE_ROOT_PC,
    OBJECT_STORAGE_ROOT_ACC,
    OBJECT_STORAGE_MAX_FILE_SIZE,
)
from open_webui.storage.object_storage import get_object_storage_provider, ObjectStorageProvider
from open_webui.utils.auth import get_verified_user

log = logging.getLogger(__name__)

router = APIRouter()


############################
# Business enum -> bucket mapping (frontend cannot specify the real bucket)
############################


class BusinessBucket(str, Enum):
    VOC = 'VOC'
    PC = 'PC'
    ACC = 'ACC'


BUSINESS_BUCKET_MAP = {
    BusinessBucket.VOC: OBJECT_STORAGE_BUCKET_VOC,
    BusinessBucket.PC: OBJECT_STORAGE_BUCKET_PC,
    BusinessBucket.ACC: OBJECT_STORAGE_BUCKET_ACC,
}

# Per-business root prefix inside the bucket. The final object key is
# {root}/{directory}/{uuid8}_{filename}, isolating each business under its own
# root (e.g. ACC -> lenovo-sales-agent/acc, VOC -> lenovo-novadata-prod/voc_agent).
BUSINESS_ROOT_MAP = {
    BusinessBucket.VOC: OBJECT_STORAGE_ROOT_VOC,
    BusinessBucket.PC: OBJECT_STORAGE_ROOT_PC,
    BusinessBucket.ACC: OBJECT_STORAGE_ROOT_ACC,
}


############################
# Validation rules (see design doc 4.3)
############################

MAX_DIRECTORY_LENGTH = 256
_DIRECTORY_ALLOWED = re.compile(r'^[A-Za-z0-9._/-]+$')
_FILENAME_ALLOWED = re.compile(r'^[A-Za-z0-9._-]+$')
_UUID_PREFIX_LEN = 8


def normalize_directory(directory: Optional[str]) -> str:
    """Validate and normalize the caller-supplied directory prefix.

    Returns the cleaned directory (no leading/trailing slash), or '' when empty.
    Raises HTTPException(400) on any illegal input — never silently rewrites, so
    the caller is not misled about where the object landed.
    """
    if not directory:
        return ''

    directory = directory.strip()
    if directory in ('', '/'):
        return ''

    # Strip surrounding slashes before validation so '/a/b/' -> 'a/b'.
    directory = directory.strip('/')
    if not directory:
        return ''

    if len(directory) > MAX_DIRECTORY_LENGTH:
        raise HTTPException(status_code=400, detail='Directory path is too long')

    if '\\' in directory or '//' in directory:
        raise HTTPException(status_code=400, detail='Invalid directory path')

    if not _DIRECTORY_ALLOWED.match(directory):
        raise HTTPException(status_code=400, detail='Invalid characters in directory path')

    segments = directory.split('/')
    if any(seg in ('', '.', '..') for seg in segments):
        raise HTTPException(status_code=400, detail='Invalid directory path')

    return directory


def sanitize_filename(filename: Optional[str]) -> str:
    """Strip any client path and validate the bare filename.

    Raises HTTPException(400) when empty or containing illegal characters.
    """
    if not filename:
        raise HTTPException(status_code=400, detail='Missing filename')

    # Drop any client-supplied directory component.
    name = os.path.basename(filename.replace('\\', '/'))
    if not name or name in ('.', '..'):
        raise HTTPException(status_code=400, detail='Invalid filename')

    if not _FILENAME_ALLOWED.match(name):
        raise HTTPException(status_code=400, detail='Invalid characters in filename')

    return name


def build_object_key(root: str, directory: str, stored_filename: str) -> str:
    """Compose {root}/{directory}/{stored_filename}.

    `root` is the per-business root prefix (server-controlled, from the business
    enum); `directory` is the caller-specified path. Empty segments are skipped,
    so the key degrades gracefully (e.g. no directory -> {root}/{filename};
    no root -> {directory}/{filename}).
    """
    parts = []
    if root:
        parts.append(root.strip('/'))
    if directory:
        parts.append(directory)
    parts.append(stored_filename)
    return '/'.join(parts)


############################
# Provider singleton (lazy; reused across requests)
############################

_provider_instance: Optional[ObjectStorageProvider] = None


def _get_provider() -> ObjectStorageProvider:
    """Return a cached provider instance, building it on first use.

    NotImplementedError (reserved xcloud / local_s3) -> 501.
    Any other construction failure (e.g. missing credentials) -> 500.
    """
    global _provider_instance
    if _provider_instance is not None:
        return _provider_instance

    try:
        _provider_instance = get_object_storage_provider()
    except NotImplementedError as e:
        log.warning(f'Object storage provider not implemented: {e}')
        raise HTTPException(status_code=501, detail='Provider not implemented')
    except Exception as e:
        log.exception(f'Failed to initialize object storage provider: {e}')
        raise HTTPException(status_code=500, detail='Object storage not available')

    return _provider_instance


############################
# Response model
############################


class ObjectStorageUploadResponse(BaseModel):
    success: bool
    provider: str
    bucket: str
    business: str
    object_key: str
    uri: str
    url: str
    size: int
    content_type: str
    filename: str
    original_filename: str


############################
# Upload endpoint
############################

_READ_CHUNK = 1024 * 1024  # 1MB


@router.post('/upload', response_model=ObjectStorageUploadResponse)
async def upload_object(
    request: Request,
    file: UploadFile = File(...),
    business: BusinessBucket = Form(...),
    directory: Optional[str] = Form(None),
    user=Depends(get_verified_user),
):
    """Upload a single file to object storage and return a permanent public download URL."""
    bucket = BUSINESS_BUCKET_MAP.get(business)
    if not bucket:
        # business is enum-validated by FastAPI; this guards an unmapped enum.
        raise HTTPException(status_code=400, detail='Invalid business')

    clean_dir = normalize_directory(directory)
    root = BUSINESS_ROOT_MAP.get(business, '')
    original_filename = file.filename or ''
    base_name = sanitize_filename(original_filename)
    stored_filename = f'{uuid.uuid4().hex[:_UUID_PREFIX_LEN]}_{base_name}'
    object_key = build_object_key(root, clean_dir, stored_filename)

    # Early rejection via Content-Length when present, before reading the body.
    content_length = request.headers.get('content-length')
    if content_length and content_length.isdigit() and int(content_length) > OBJECT_STORAGE_MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail='File too large')

    # Stream to a spooled temp file, enforcing the size cap as we read so a large
    # upload can be aborted without buffering the whole file in memory.
    import tempfile

    size = 0
    spooled = tempfile.SpooledTemporaryFile(max_size=_READ_CHUNK * 8)
    try:
        while True:
            chunk = await file.read(_READ_CHUNK)
            if not chunk:
                break
            size += len(chunk)
            if size > OBJECT_STORAGE_MAX_FILE_SIZE:
                spooled.close()
                raise HTTPException(status_code=413, detail='File too large')
            spooled.write(chunk)
    finally:
        await file.close()

    if size == 0:
        spooled.close()
        raise HTTPException(status_code=400, detail='Empty file')

    spooled.seek(0)
    content_type = file.content_type or 'application/octet-stream'

    provider = _get_provider()
    try:
        result = provider.upload(spooled, bucket, object_key, content_type)
        uri = provider.build_uri(bucket, object_key)
        url = provider.generate_public_url(bucket, object_key)
    except HTTPException:
        raise
    except Exception as e:
        # Detail is logged inside the provider; keep the client message generic.
        log.exception(f'Object storage upload failed: {e}')
        raise HTTPException(status_code=500, detail='Upload failed')
    finally:
        spooled.close()

    return ObjectStorageUploadResponse(
        success=True,
        provider=OBJECT_STORAGE_PROVIDER,
        bucket=bucket,
        business=business.value,
        object_key=object_key,
        uri=uri,
        url=url,
        size=result.size or size,
        content_type=content_type,
        filename=stored_filename,
        original_filename=original_filename,
    )
