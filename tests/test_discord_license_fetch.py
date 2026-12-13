from datetime import UTC, datetime
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from tradepit.core.license import format_license_message, issue_token
from tradepit.integrations.discord.license_fetch import resolve_license_token


def test_resolve_from_env(tmp_path: Path) -> None:
    private_key = Ed25519PrivateKey.generate()
    pub = tmp_path / "pub.pem"
    pub.write_bytes(
        private_key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )
    now = datetime.now(UTC)
    period = f"{now.year:04d}-{now.month:02d}"
    token = issue_token(private_key, period=period)
    status = resolve_license_token(
        env_token=token,
        bot_token="",
        license_channel_id="",
        public_key_path=str(pub),
    )
    assert status.ok is True


def test_resolve_from_discord_messages(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import tradepit.integrations.discord.license_fetch as mod

    private_key = Ed25519PrivateKey.generate()
    pub = tmp_path / "pub.pem"
    pub.write_bytes(
        private_key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )
    now = datetime.now(UTC)
    period = f"{now.year:04d}-{now.month:02d}"
    token = issue_token(private_key, period=period)
    message = format_license_message(token, period=period)

    def fake_fetch(token: str, channel_id: str, *, limit: int = 20):
        return [{"id": "1", "content": message}]

    monkeypatch.setattr(mod, "fetch_channel_messages", fake_fetch)
    status = resolve_license_token(
        env_token="",
        bot_token="bot-token",
        license_channel_id="123",
        public_key_path=str(pub),
    )
    assert status.ok is True
    assert status.period == period
