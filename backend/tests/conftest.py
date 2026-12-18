"""Pytest fixtures for Convo backend tests."""

import io
import math
import struct
import wave
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api.deps import get_storage_backend
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.storage.local import LocalStorageBackend


def make_wav_bytes(duration_sec: float = 1.0, sample_rate: int = 16000) -> bytes:
    """Generate a valid mono PCM16 WAV file in memory."""
    buf = io.BytesIO()
    num_samples = int(duration_sec * sample_rate)
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(num_samples):
            val = int(12000 * math.sin(2 * math.pi * 440.0 * i / sample_rate))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(bytes(frames))
    return buf.getvalue()


@pytest.fixture()
def tmp_storage(tmp_path: Path) -> LocalStorageBackend:
    return LocalStorageBackend(root_dir=tmp_path / "storage")


@pytest.fixture()
def test_db_session(tmp_path: Path):
    db_path = tmp_path / "test_convo.db"
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


@pytest.fixture()
def client(test_db_session, tmp_storage: LocalStorageBackend):
    app = create_app()

    def _override_get_db():
        try:
            yield test_db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_storage_backend] = lambda: tmp_storage

    with TestClient(app) as test_client:
        yield test_client
