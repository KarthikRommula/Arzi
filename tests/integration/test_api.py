"""HTTP API: the app must start and show its main screen with no keys at all."""

import asyncio
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from arzi.core.config import Settings
from arzi.web.app import create_app

_MP: list[pytest.MonkeyPatch] = []

KEYS = {"SARVAM_API_KEY": "sarvam-test-key"}


def make_client(tmp_path: Path, **env: str) -> TestClient:
    """Build the app from environment variables only, as Docker would."""
    mp = _MP[-1]
    mp.setenv("ARZI_DATA_DIR", str(tmp_path))
    for key, value in env.items():
        mp.setenv(key, value)
    return TestClient(create_app(Settings(_env_file=None)))


@pytest.fixture(autouse=True)
def no_real_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    _MP.append(monkeypatch)


def test_home_page_is_arzi(tmp_path: Path) -> None:
    r = make_client(tmp_path).get("/")
    assert r.status_code == 200
    assert "Arzi" in r.text


@pytest.mark.parametrize(
    "path",
    [
        "/app",
        "/app/",
        "/app/letters",
        "/app/letters/c_3f9a1b2c4d5e",
        "/app/history",
        "/app/history/callers/u_7d2c9e41a0b3",
        "/app/history/calls/c_3f9a1b2c4d5e",
    ],
)
def test_every_app_address_serves_the_app(tmp_path: Path, path: str) -> None:
    r = make_client(tmp_path).get(path)
    assert r.status_code == 200
    assert 'id="screen-home"' in r.text
    assert r.headers["cache-control"] == "no-cache"


def test_the_old_app_address_moves_to_app(tmp_path: Path) -> None:
    r = make_client(tmp_path).get("/app.html?x=1", follow_redirects=False)
    assert r.status_code == 301
    assert r.headers["location"] == "/app?x=1"


def test_an_unknown_page_is_still_not_found(tmp_path: Path) -> None:
    assert make_client(tmp_path).get("/nope").status_code == 404


def test_config_without_keys_is_not_live(tmp_path: Path) -> None:
    body = make_client(tmp_path).get("/api/config").json()
    assert body["live"] is False
    assert body["reason"] == "not_set_up"
    assert body["tts"] is False


def test_config_with_sarvam_key_offers_the_spoken_guide(tmp_path: Path) -> None:
    body = make_client(tmp_path, **KEYS).get("/api/config").json()
    assert body["tts"] is True
    assert body["live"] is False  # the website call is not connected to the agent yet
    assert body["languages"][0]["code"] == "en"


def test_tts_without_sarvam_key_says_key_not_set(tmp_path: Path) -> None:
    r = make_client(tmp_path).post("/api/tts", json={"text": "నమస్తే", "lang": "te"})
    assert r.status_code == 503


def test_tts_rejects_long_text(tmp_path: Path) -> None:
    r = make_client(tmp_path, **KEYS).post("/api/tts", json={"text": "x" * 3000, "lang": "te"})
    assert r.status_code == 422


def test_tts_uses_the_sarvam_voice_and_caches_each_phrase(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    async def sarvam_voice(text: str, lang: str, settings: object) -> bytes:
        calls.append(text)
        return b"RIFFbulbul"

    monkeypatch.setattr("arzi.web.app.synthesize", sarvam_voice)
    client = make_client(tmp_path, **KEYS)
    for _ in range(2):
        r = client.post("/api/tts", json={"text": "నమస్తే", "lang": "te"})
        assert r.status_code == 200
        assert r.headers["content-type"] == "audio/wav"
        assert r.content == b"RIFFbulbul"
    assert calls == ["నమస్తే"]
    # Sarvam heard it once, so its characters are counted once (for the Admin portal's receipt)
    store = client.app.state.services.store  # type: ignore[attr-defined]
    (today,) = asyncio.run(store.usage(date(2000, 1, 1), date(2100, 1, 1)))
    assert (today.tts, today.transliterate) == (len("నమస్తే"), 0)
