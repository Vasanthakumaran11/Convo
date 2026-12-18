"""AudioPreprocessingService unit tests."""

from pathlib import Path

from app.services.audio_preprocessing import AudioPreprocessingService
from tests.conftest import make_wav_bytes


def test_extract_metadata_and_normalize(tmp_path: Path):
    src = tmp_path / "sample.wav"
    src.write_bytes(make_wav_bytes(duration_sec=1.0, sample_rate=22050))

    service = AudioPreprocessingService()
    meta = service.extract_metadata(src)
    assert meta.format == "wav"
    assert meta.sample_rate == 22050
    assert meta.channels == 1
    assert meta.duration_seconds is not None and 0.9 <= meta.duration_seconds <= 1.1

    out = tmp_path / "normalized.wav"
    service.normalize_to_wav(src, out)
    assert out.is_file()

    norm_meta = service.extract_metadata(out)
    assert norm_meta.sample_rate == 16000
    assert norm_meta.channels == 1
