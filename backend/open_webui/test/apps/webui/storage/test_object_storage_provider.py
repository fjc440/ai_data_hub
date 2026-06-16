"""Unit tests for the generic object-storage provider abstraction.

The Aliyun OSS provider is exercised with the oss2 SDK fully mocked, so these
tests verify our wiring (per-bucket handle reuse, permanent public URL building,
size accounting, config guard, reserved-provider behavior) without any network
access.

WHY these matter:
- upload() must report the SERVER-confirmed byte count, not a client-trusted one.
- a single credential pair must serve multiple buckets (VOC vs PC/ACC live in
  different buckets) — a per-bucket handle that is cached, not rebuilt each call.
- reserved providers must fail loudly (NotImplementedError) so the router can
  return 501 instead of silently "succeeding".
"""

import io
from unittest.mock import MagicMock

import pytest

from open_webui.storage import object_storage as objstore


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setattr(objstore, 'ALIYUN_OSS_ENDPOINT', 'oss-cn-hangzhou.aliyuncs.com')
    monkeypatch.setattr(objstore, 'ALIYUN_OSS_ACCESS_KEY_ID', 'ak-id')
    monkeypatch.setattr(objstore, 'ALIYUN_OSS_ACCESS_KEY_SECRET', 'ak-secret')


def _install_fake_oss2(monkeypatch):
    """Inject a fake `oss2` module so `import oss2` inside the provider succeeds.

    Returns (fake_module, bucket_handle) where bucket_handle is the MagicMock
    every oss2.Bucket(...) call returns, so assertions can inspect it.
    """
    bucket_handle = MagicMock(name='bucket_handle')
    put_result = MagicMock()
    put_result.content_length = 123
    bucket_handle.put_object.return_value = put_result
    bucket_handle.sign_url.return_value = 'https://signed.example/obj?Signature=x'

    fake = MagicMock(name='oss2')
    fake.Auth.return_value = MagicMock(name='auth')
    fake.Bucket.return_value = bucket_handle

    import sys

    monkeypatch.setitem(sys.modules, 'oss2', fake)
    return fake, bucket_handle


class TestAliyunOSSProvider:
    def test_requires_credentials(self, monkeypatch):
        # Missing config must fail loudly at construction, not at upload time.
        monkeypatch.setattr(objstore, 'ALIYUN_OSS_ENDPOINT', None)
        monkeypatch.setattr(objstore, 'ALIYUN_OSS_ACCESS_KEY_ID', None)
        monkeypatch.setattr(objstore, 'ALIYUN_OSS_ACCESS_KEY_SECRET', None)
        with pytest.raises(RuntimeError):
            objstore.AliyunOSSProvider()

    def test_upload_passes_stream_and_content_type(self, configured, monkeypatch):
        _, bucket_handle = _install_fake_oss2(monkeypatch)
        provider = objstore.AliyunOSSProvider()

        data = io.BytesIO(b'hello')
        result = provider.upload(data, 'lenovo-sales-agent', 'PC/x/abc_f.txt', 'text/plain')

        bucket_handle.put_object.assert_called_once()
        args, kwargs = bucket_handle.put_object.call_args
        assert args[0] == 'PC/x/abc_f.txt'
        assert args[1] is data
        assert kwargs['headers'] == {'Content-Type': 'text/plain'}
        # size comes from the server-confirmed content_length, not the input.
        assert result.size == 123
        assert result.bucket == 'lenovo-sales-agent'
        assert result.object_key == 'PC/x/abc_f.txt'

    def test_upload_size_falls_back_to_stream_position(self, configured, monkeypatch):
        fake, bucket_handle = _install_fake_oss2(monkeypatch)
        # Simulate an SDK result without content_length.
        result_obj = MagicMock(spec=[])  # no content_length attribute
        bucket_handle.put_object.return_value = result_obj
        provider = objstore.AliyunOSSProvider()

        data = io.BytesIO(b'abcdef')
        data.seek(6)  # pretend the SDK read 6 bytes
        result = provider.upload(data, 'b', 'k', 'application/octet-stream')
        assert result.size == 6

    def test_public_url_is_permanent_virtual_hosted(self, configured, monkeypatch):
        _install_fake_oss2(monkeypatch)
        provider = objstore.AliyunOSSProvider()

        # Public-read bucket -> permanent, unsigned virtual-hosted URL (no expiry).
        url = provider.generate_public_url('lenovo-sales-agent', 'PC/x/abc_f.txt')
        assert url == 'https://lenovo-sales-agent.oss-cn-hangzhou.aliyuncs.com/PC/x/abc_f.txt'

    def test_public_url_strips_endpoint_scheme(self, monkeypatch):
        # Endpoint configured with a scheme must not produce a doubled scheme.
        monkeypatch.setattr(objstore, 'ALIYUN_OSS_ENDPOINT', 'https://oss-cn-hangzhou.aliyuncs.com')
        monkeypatch.setattr(objstore, 'ALIYUN_OSS_ACCESS_KEY_ID', 'ak-id')
        monkeypatch.setattr(objstore, 'ALIYUN_OSS_ACCESS_KEY_SECRET', 'ak-secret')
        _install_fake_oss2(monkeypatch)
        provider = objstore.AliyunOSSProvider()

        url = provider.generate_public_url('b', 'k.txt')
        assert url == 'https://b.oss-cn-hangzhou.aliyuncs.com/k.txt'

    def test_bucket_handles_are_cached_per_bucket(self, configured, monkeypatch):
        fake, _ = _install_fake_oss2(monkeypatch)
        provider = objstore.AliyunOSSProvider()

        provider.upload(io.BytesIO(b'a'), 'bucket-a', 'k1', 'text/plain')
        provider.upload(io.BytesIO(b'b'), 'bucket-a', 'k2', 'text/plain')
        provider.upload(io.BytesIO(b'c'), 'bucket-b', 'k3', 'text/plain')

        # Two distinct buckets -> exactly two Bucket() constructions, reused after.
        assert fake.Bucket.call_count == 2

    def test_build_uri(self, configured, monkeypatch):
        _install_fake_oss2(monkeypatch)
        provider = objstore.AliyunOSSProvider()
        assert provider.build_uri('b', 'PC/k.txt') == 'oss://b/PC/k.txt'

    def test_upload_propagates_sdk_error(self, configured, monkeypatch):
        _, bucket_handle = _install_fake_oss2(monkeypatch)
        bucket_handle.put_object.side_effect = RuntimeError('oss down')
        provider = objstore.AliyunOSSProvider()
        with pytest.raises(RuntimeError):
            provider.upload(io.BytesIO(b'x'), 'b', 'k', 'text/plain')


class TestProviderFactory:
    def test_aliyun(self, configured, monkeypatch):
        _install_fake_oss2(monkeypatch)
        assert isinstance(objstore.get_object_storage_provider('aliyun'), objstore.AliyunOSSProvider)

    def test_xcloud_reserved(self):
        with pytest.raises(NotImplementedError):
            objstore.get_object_storage_provider('xcloud')

    def test_local_s3_reserved(self):
        with pytest.raises(NotImplementedError):
            objstore.get_object_storage_provider('local_s3')

    def test_unknown_provider(self):
        with pytest.raises(RuntimeError):
            objstore.get_object_storage_provider('does-not-exist')
