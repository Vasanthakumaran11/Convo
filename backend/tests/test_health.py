"""Health endpoint tests."""


def test_health_endpoint(client):
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["database_ok"] is True
    assert "device" in body["data"]


def test_models_health_endpoint(client):
    resp = client.get("/api/v1/health/models")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    models = body["data"]["models"]
    assert len(models) == 4
    assert any("faster-whisper" in m["name"] for m in models)
    assert any("Speaker Diarization" in m["name"] for m in models)
    assert any("SepFormer" in m["name"] for m in models)
    assert any("PANNs CNN14" in m["name"] for m in models)
