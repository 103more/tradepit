from datetime import UTC, datetime
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from tradepit.core.license import (
    evaluate_license,
    format_license_message,
    issue_token,
    parse_license_message,
    verify_token,
)


def _write_public_pem(path: Path, private_key: Ed25519PrivateKey) -> None:
    path.write_bytes(
        private_key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )


def test_issue_and_verify_current_month(tmp_path: Path) -> None:
    private_key = Ed25519PrivateKey.generate()
    pub = tmp_path / "pub.pem"
    _write_public_pem(pub, private_key)
    now = datetime(2026, 4, 15, tzinfo=UTC)
    token = issue_token(private_key, period="2026-04")
    claims = verify_token(token, public_key_path=pub, now=now)
    assert claims.period == "2026-04"
    assert claims.tier == "streamer"
    status = evaluate_license(token, public_key_path=pub, now=now)
    assert status.ok is True
    assert status.trade_share_allowed is True


def test_expired_period_is_restricted(tmp_path: Path) -> None:
    private_key = Ed25519PrivateKey.generate()
    pub = tmp_path / "pub.pem"
    _write_public_pem(pub, private_key)
    token = issue_token(private_key, period="2026-03")
    status = evaluate_license(
        token,
        public_key_path=pub,
        now=datetime(2026, 4, 1, tzinfo=UTC),
    )
    assert status.ok is False
    assert status.trade_share_allowed is False
    assert status.reason == "expired"


def test_tampered_token_rejected(tmp_path: Path) -> None:
    private_key = Ed25519PrivateKey.generate()
    pub = tmp_path / "pub.pem"
    _write_public_pem(pub, private_key)
    token = issue_token(private_key, period="2026-04")
    bad = token[:-4] + ("AAAA" if not token.endswith("AAAA") else "BBBB")
    status = evaluate_license(
        bad,
        public_key_path=pub,
        now=datetime(2026, 4, 1, tzinfo=UTC),
    )
    assert status.ok is False
    assert status.reason in {"invalid_signature", "invalid"}


def test_parse_license_message_roundtrip(tmp_path: Path) -> None:
    private_key = Ed25519PrivateKey.generate()
    pub = tmp_path / "pub.pem"
    _write_public_pem(pub, private_key)
    token = issue_token(private_key, period="2026-04")
    message = format_license_message(token, period="2026-04")
    period, parsed = parse_license_message(message)
    assert period == "2026-04"
    assert parsed == token


def test_missing_token_restricted() -> None:
    status = evaluate_license("")
    assert status.ok is False
    assert status.reason == "missing"
    assert status.trade_share_allowed is False
