"""Audio upload, listing, streaming, and deletion API tests."""

from tests.conftest import make_wav_bytes


def test_audio_upload_list_stream_and_delete(client):
    wav_data = make_wav_bytes(duration_sec=0.5)
    upload_resp = client.post(
        "/api/v1/audio/upload",
        files={"file": ("meeting.wav", wav_data, "audio/wav")},
        data={"source_type": "upload"},
    )
    assert upload_resp.status_code == 201
    audio = upload_resp.json()["data"]
    audio_id = audio["id"]
    assert audio["original_filename"] == "meeting.wav"
    assert audio["format"] == "wav"

    list_resp = client.get("/api/v1/audio")
    assert list_resp.status_code == 200
    assert list_resp.json()["data"]["total"] == 1

    stream_resp = client.get(f"/api/v1/audio/{audio_id}/stream")
    assert stream_resp.status_code == 200
    assert stream_resp.content == wav_data

    del_resp = client.delete(f"/api/v1/audio/{audio_id}")
    assert del_resp.status_code == 200
    assert client.get(f"/api/v1/audio/{audio_id}").status_code == 404


def test_reject_unsupported_extension(client):
    resp = client.post(
        "/api/v1/audio/upload",
        files={"file": ("notes.txt", b"not audio", "text/plain")},
    )
    assert resp.status_code == 422
    assert resp.json()["success"] is False
