"""LocalStorageBackend unit tests."""

import io

import pytest


def test_storage_save_exists_and_delete(tmp_storage):
    key = tmp_storage.save_file(io.BytesIO(b"hello audio"), "raw/test.wav")
    assert key == "raw/test.wav"
    assert tmp_storage.exists(key) is True
    assert tmp_storage.get_local_path(key).read_bytes() == b"hello audio"

    tmp_storage.delete(key)
    assert tmp_storage.exists(key) is False


def test_storage_prevents_path_traversal(tmp_storage):
    with pytest.raises(ValueError):
        tmp_storage.save_file(io.BytesIO(b"bad"), "../../escape.wav")
