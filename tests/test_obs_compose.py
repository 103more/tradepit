"""Compose and settings coverage for host OBS connectivity from containers."""

from pathlib import Path

import pytest

from tradepit.config import load_settings

_COMPOSE_PATH = Path(__file__).resolve().parents[1] / "docker-compose.yml"
_ENV_EXAMPLE_PATH = Path(__file__).resolve().parents[1] / ".env.example"


def test_compose_obs_service_reaches_host_gateway() -> None:
    text = _COMPOSE_PATH.read_text(encoding="utf-8")
    obs_block = text.split("tradepit-obs:", maxsplit=1)[1]
    assert "host.docker.internal:host-gateway" in obs_block
    assert "ws://host.docker.internal:4455" in obs_block
    assert "TRADEPIT_OBS_WS_URL" in obs_block


def test_env_example_leaves_obs_url_empty_for_compose_default() -> None:
    lines = _ENV_EXAMPLE_PATH.read_text(encoding="utf-8").splitlines()
    values = [
        line.split("=", maxsplit=1)[1]
        for line in lines
        if line.startswith("TRADEPIT_OBS_WS_URL=")
    ]
    assert values == [""]


def test_load_settings_obs_url_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TRADEPIT_OBS_WS_URL", raising=False)
    settings = load_settings()
    assert settings.obs_ws_url == "ws://127.0.0.1:4455"


def test_load_settings_obs_url_empty_uses_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TRADEPIT_OBS_WS_URL", "")
    settings = load_settings()
    assert settings.obs_ws_url == "ws://127.0.0.1:4455"


def test_load_settings_obs_url_and_password_from_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TRADEPIT_OBS_WS_URL", "ws://host.docker.internal:4455")
    monkeypatch.setenv("TRADEPIT_OBS_WS_PASSWORD", "example-password")
    settings = load_settings()
    assert settings.obs_ws_url == "ws://host.docker.internal:4455"
    assert settings.obs_ws_password == "example-password"
