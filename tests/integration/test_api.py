"""HTTP API: the app must start and show its main screen with no keys at all."""

import base64
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from arzi.core.config import Settings
from arzi.web.app import create_app

_MP: list[pytest.MonkeyPatch] = []

LK = {
    "LIVEKIT_URL": "wss://example.livekit.cloud",
    "LIVEKIT_API_KEY": "key",
    "LIVEKIT_API_SECRET": "secret-secret-secret-secret-secret",
}


def make_client(tmp_path: Path, **env: str) -> TestClient:
    """Build the app from environment variables only, as Docker would."""
    mp = _MP[-1]
    mp.setenv("ARZI_DATA_DIR", str(tmp_path))
    for key, value in env.items():
        mp.setenv(key, value)
    return TestClient(create_app(Settings(_env_file=None)))


@pytest.fixture(autouse=True)
def no_real_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in ["LIVEKIT_URL", "LIVEKIT_API_KEY", "LIVEKIT_API_SECRET", "ARZI_VOICE_PROVIDER"]:
        monkeypatch.delenv(key, raising=False)
    _MP.append(monkeypatch)


def test_home_page_is_arzi(tmp_path: Path) -> None:
    r = make_client(tmp_path).get("/")
    assert r.status_code == 200
    assert "Arzi" in r.text


def test_config_without_keys_is_not_live(tmp_path: Path) -> None:
    body = make_client(tmp_path).get("/api/config").json()
    assert body["live"] is False
    assert body["reason"] == "keys_not_set"
    assert body["tts"] is False


def test_config_with_livekit_keys_is_live_with_voice(tmp_path: Path) -> None:
    body = make_client(tmp_path, **LK).get("/api/config").json()
    assert body["live"] is True
    assert body["tts"] is True
    assert body["languages"][0]["code"] == "en"


def test_session_without_keys_is_unavailable(tmp_path: Path) -> None:
    body = make_client(tmp_path).post("/api/session", json={"language": "te"}).json()
    assert body == {"mode": "unavailable", "reason": "keys_not_set"}


def test_session_with_livekit_keys_returns_token(tmp_path: Path) -> None:
    body = make_client(tmp_path, **LK).post("/api/session", json={"language": "te"}).json()
    assert body["mode"] == "live"
    assert body["url"] == "wss://example.livekit.cloud"
    assert body["token"].count(".") == 2


def test_session_tells_the_agent_the_chosen_language(tmp_path: Path) -> None:
    client = make_client(tmp_path, **LK)
    token = client.post("/api/session", json={"language": "hi", "chosen": True}).json()["token"]
    payload = token.split(".")[1]
    claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    meta = json.loads(claims["roomConfig"]["agents"][0]["metadata"])
    assert meta == {"language": "hi", "chosen": True}


def test_tts_without_livekit_keys_says_key_not_set(tmp_path: Path) -> None:
    r = make_client(tmp_path).post("/api/tts", json={"text": "నమస్తే", "lang": "te"})
    assert r.status_code == 503


def test_tts_rejects_long_text(tmp_path: Path) -> None:
    r = make_client(tmp_path, **LK).post("/api/tts", json={"text": "x" * 3000, "lang": "te"})
    assert r.status_code == 422


def test_tts_uses_livekit_voice_and_caches_each_phrase(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    async def livekit_voice(text: str, lang: str, settings: object) -> bytes:
        calls.append(text)
        return b"RIFFgemini"

    monkeypatch.setattr("arzi.web.app.synthesize_with_livekit", livekit_voice)
    client = make_client(tmp_path, **LK)
    for _ in range(2):
        r = client.post("/api/tts", json={"text": "నమస్తే", "lang": "te"})
        assert r.status_code == 200
        assert r.headers["content-type"] == "audio/wav"
        assert r.content == b"RIFFgemini"
    assert calls == ["నమస్తే"]


def test_guide_voice_defaults_to_gemini() -> None:
    s = Settings(_env_file=None)
    assert s.guide_tts_model == "google/gemini-3.8-flash-tts"
    assert s.guide_tts_voice == "Kore"
