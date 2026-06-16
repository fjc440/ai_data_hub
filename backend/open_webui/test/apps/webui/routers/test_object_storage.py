"""Tests for the generic object-storage upload router.

Two layers:
1. Pure validation/key-assembly functions — the security-critical logic
   (path traversal rejection, bucket selection, uuid-prefixed filenames).
2. The POST /upload endpoint mounted on a minimal FastAPI app with auth
   overridden and the storage provider patched, so no DB / network is needed.

WHY these matter:
- The frontend MUST NOT be able to choose the real bucket or escape its
  directory via `..` / absolute paths — these encode that boundary.
- Oversized and empty uploads must be rejected (413 / 400) rather than reaching
  the object store.
- Reserved providers must surface as 501, not a 500 or a fake success.
"""

import io
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from open_webui.routers import object_storage as router_mod
from open_webui.storage.object_storage import UploadResult


# --------------------------------------------------------------------------
# 1. Pure logic
# --------------------------------------------------------------------------


class TestNormalizeDirectory:
    def test_empty_variants(self):
        assert router_mod.normalize_directory(None) == ''
        assert router_mod.normalize_directory('') == ''
        assert router_mod.normalize_directory('   ') == ''
        assert router_mod.normalize_directory('/') == ''

    def test_strips_surrounding_slashes(self):
        assert router_mod.normalize_directory('/2026/06/reports/') == '2026/06/reports'

    def test_plain_path(self):
        assert router_mod.normalize_directory('2026/06/reports') == '2026/06/reports'

    @pytest.mark.parametrize(
        'bad',
        [
            '../etc/passwd',
            'a/../b',
            'a//b',
            'a/./b',
            'a\\b',
            'reports/<script>',
            'a/ b',  # space is not allowed
        ],
    )
    def test_rejects_illegal_paths(self, bad):
        with pytest.raises(router_mod.HTTPException) as exc:
            router_mod.normalize_directory(bad)
        assert exc.value.status_code == 400

    def test_rejects_too_long(self):
        with pytest.raises(router_mod.HTTPException) as exc:
            router_mod.normalize_directory('a/' * 200)
        assert exc.value.status_code == 400


class TestSanitizeFilename:
    def test_plain(self):
        assert router_mod.sanitize_filename('sales.xlsx') == 'sales.xlsx'

    def test_strips_client_path(self):
        assert router_mod.sanitize_filename('/tmp/evil/sales.xlsx') == 'sales.xlsx'
        assert router_mod.sanitize_filename('C:\\Users\\a\\sales.xlsx') == 'sales.xlsx'

    @pytest.mark.parametrize('bad', ['', None, '..', '.', 'a b.txt', 'naïve.txt'])
    def test_rejects_illegal(self, bad):
        with pytest.raises(router_mod.HTTPException) as exc:
            router_mod.sanitize_filename(bad)
        assert exc.value.status_code == 400

    def test_path_bearing_name_is_stripped_not_rejected(self):
        # A filename carrying a path is reduced to its basename (client path
        # stripped) — this is the security intent, not an error.
        assert router_mod.sanitize_filename('a/b') == 'b'


class TestBuildObjectKey:
    def test_with_root_and_directory(self):
        # Final key is {root}/{directory}/{stored_filename}.
        key = router_mod.build_object_key('acc', '2026/06', 'abcd1234_sales.xlsx')
        assert key == 'acc/2026/06/abcd1234_sales.xlsx'

    def test_without_directory(self):
        # Empty directory degrades to {root}/{stored_filename}.
        key = router_mod.build_object_key('voc_agent', '', 'abcd1234_f.txt')
        assert key == 'voc_agent/abcd1234_f.txt'

    def test_without_root(self):
        # Empty root degrades to {directory}/{stored_filename}.
        key = router_mod.build_object_key('', '2026/06', 'abcd1234_f.txt')
        assert key == '2026/06/abcd1234_f.txt'

    def test_root_slashes_are_trimmed(self):
        key = router_mod.build_object_key('/acc/', '2026', 'abcd1234_f.txt')
        assert key == 'acc/2026/abcd1234_f.txt'


class TestBucketMap:
    def test_voc_separate_bucket(self):
        assert router_mod.BUSINESS_BUCKET_MAP[router_mod.BusinessBucket.VOC] == 'lenovo-novadata-prod'

    def test_pc_acc_share_bucket(self):
        assert (
            router_mod.BUSINESS_BUCKET_MAP[router_mod.BusinessBucket.PC]
            == router_mod.BUSINESS_BUCKET_MAP[router_mod.BusinessBucket.ACC]
            == 'lenovo-sales-agent'
        )


class TestRootMap:
    def test_business_root_prefixes(self):
        # Each business is isolated under its own root inside the bucket.
        assert router_mod.BUSINESS_ROOT_MAP[router_mod.BusinessBucket.VOC] == 'voc_agent'
        assert router_mod.BUSINESS_ROOT_MAP[router_mod.BusinessBucket.PC] == 'pc'
        assert router_mod.BUSINESS_ROOT_MAP[router_mod.BusinessBucket.ACC] == 'acc'


# --------------------------------------------------------------------------
# 2. Endpoint integration (minimal app, mocked auth + provider)
# --------------------------------------------------------------------------


@pytest.fixture
def client(monkeypatch):
    app = FastAPI()
    app.include_router(router_mod.router, prefix='/api/v1/object-storage')

    # Override auth so no DB/token is needed.
    app.dependency_overrides[router_mod.get_verified_user] = lambda: MagicMock(id='u1', role='user')

    # Reset the lazily-built provider singleton between tests.
    monkeypatch.setattr(router_mod, '_provider_instance', None)
    return TestClient(app)


def _patch_provider(monkeypatch, *, size=5, upload_exc=None):
    provider = MagicMock()
    if upload_exc is not None:
        provider.upload.side_effect = upload_exc
    else:
        provider.upload.return_value = UploadResult(bucket='b', object_key='k', size=size)
    provider.build_uri.return_value = 'oss://lenovo-sales-agent/PC/k'
    provider.generate_public_url.return_value = (
        'https://lenovo-sales-agent.oss-cn-hangzhou.aliyuncs.com/PC/k'
    )
    monkeypatch.setattr(router_mod, '_get_provider', lambda: provider)
    return provider


def test_upload_success(client, monkeypatch):
    provider = _patch_provider(monkeypatch, size=5)
    resp = client.post(
        '/api/v1/object-storage/upload',
        data={'business': 'PC', 'directory': '2026/06/reports'},
        files={'file': ('sales.xlsx', b'hello', 'application/octet-stream')},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body['success'] is True
    assert body['bucket'] == 'lenovo-sales-agent'
    assert body['business'] == 'PC'
    assert body['original_filename'] == 'sales.xlsx'
    # Key is {business root}/{caller directory}/{uuid-prefixed filename}.
    # PC -> root 'pc', so the key lives under pc/.
    assert body['object_key'].startswith('pc/2026/06/reports/')
    assert body['object_key'].endswith('_sales.xlsx')
    assert body['filename'].endswith('_sales.xlsx')
    assert body['url'].startswith('https://')
    # Public-read bucket: permanent URL, no expiry field in the response.
    assert 'url_expires_in' not in body
    assert body['size'] == 5

    # Provider was called with the server-selected bucket, not anything client-supplied.
    bucket_arg = provider.upload.call_args.args[1]
    assert bucket_arg == 'lenovo-sales-agent'


def test_upload_invalid_business_rejected_by_enum(client, monkeypatch):
    _patch_provider(monkeypatch)
    resp = client.post(
        '/api/v1/object-storage/upload',
        data={'business': 'HACK'},
        files={'file': ('f.txt', b'x', 'text/plain')},
    )
    # FastAPI enum validation -> 422 before our handler runs.
    assert resp.status_code == 422


def test_upload_path_traversal_rejected(client, monkeypatch):
    _patch_provider(monkeypatch)
    resp = client.post(
        '/api/v1/object-storage/upload',
        data={'business': 'VOC', 'directory': '../../etc'},
        files={'file': ('f.txt', b'x', 'text/plain')},
    )
    assert resp.status_code == 400


def test_upload_empty_file_rejected(client, monkeypatch):
    _patch_provider(monkeypatch)
    resp = client.post(
        '/api/v1/object-storage/upload',
        data={'business': 'VOC'},
        files={'file': ('f.txt', b'', 'text/plain')},
    )
    assert resp.status_code == 400


def test_upload_too_large_rejected(client, monkeypatch):
    _patch_provider(monkeypatch)
    monkeypatch.setattr(router_mod, 'OBJECT_STORAGE_MAX_FILE_SIZE', 4)
    resp = client.post(
        '/api/v1/object-storage/upload',
        data={'business': 'VOC'},
        files={'file': ('f.txt', b'too-big-body', 'text/plain')},
    )
    assert resp.status_code == 413


def test_upload_provider_error_is_generic_500(client, monkeypatch):
    _patch_provider(monkeypatch, upload_exc=RuntimeError('secret bucket detail'))
    resp = client.post(
        '/api/v1/object-storage/upload',
        data={'business': 'VOC'},
        files={'file': ('f.txt', b'hello', 'text/plain')},
    )
    assert resp.status_code == 500
    # Must not leak internal detail.
    assert resp.json()['detail'] == 'Upload failed'


def test_reserved_provider_returns_501(client, monkeypatch):
    # Real _get_provider, but factory raises NotImplementedError (xcloud).
    monkeypatch.setattr(router_mod, '_provider_instance', None)
    monkeypatch.setattr(
        router_mod,
        'get_object_storage_provider',
        lambda: (_ for _ in ()).throw(NotImplementedError('xcloud')),
    )
    resp = client.post(
        '/api/v1/object-storage/upload',
        data={'business': 'VOC'},
        files={'file': ('f.txt', b'hello', 'text/plain')},
    )
    assert resp.status_code == 501
    assert resp.json()['detail'] == 'Provider not implemented'
