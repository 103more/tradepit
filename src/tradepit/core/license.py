"""Offline monthly license verify (Ed25519; no Discord SDK)."""

from __future__ import annotations

import base64
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

LICENSE_TYPE = "tradepit.license"
LICENSE_TIER = "streamer"
MESSAGE_HEADER = "TRADEPIT_LICENSE"
_PERIOD_RE = re.compile(r"^[0-9]{4}-(0[1-9]|1[0-2])$")


class LicenseError(ValueError):
    """Raised when a license token is missing, malformed, or invalid."""


@dataclass(frozen=True, slots=True)
class LicenseClaims:
    """Verified license claims for the current process."""

    tier: str
    period: str
    type: str = LICENSE_TYPE

    def to_dict(self) -> dict[str, Any]:
        return {"type": self.type, "tier": self.tier, "period": self.period}


@dataclass(frozen=True, slots=True)
class LicenseStatus:
    """Operator-safe license state (never includes the raw token)."""

    ok: bool
    trade_share_allowed: bool
    reason: str
    period: str = ""
    tier: str = ""

    def to_dict(self) -> dict[str, Any]:
        payload = {
            "ok": self.ok,
            "trade_share_allowed": self.trade_share_allowed,
            "reason": self.reason,
        }
        if self.period:
            payload["period"] = self.period
        if self.tier:
            payload["tier"] = self.tier
        return payload


def default_public_key_path() -> Path:
    """Return the packaged public key path."""
    return Path(__file__).resolve().parents[3] / "content" / "license_public_key.pem"


def load_public_key(path: str | Path | None = None) -> Ed25519PublicKey:
    """Load an Ed25519 public key from PEM."""
    key_path = Path(path) if path else default_public_key_path()
    try:
        data = key_path.read_bytes()
    except OSError as exc:
        raise LicenseError(f"public key unreadable: {key_path}") from exc
    try:
        key = serialization.load_pem_public_key(data)
    except ValueError as exc:
        raise LicenseError("public key PEM is invalid") from exc
    if not isinstance(key, Ed25519PublicKey):
        raise LicenseError("public key must be Ed25519")
    return key


def load_private_key(path: str | Path) -> Ed25519PrivateKey:
    """Load an Ed25519 private key from PEM (issuer tooling only)."""
    try:
        data = Path(path).read_bytes()
    except OSError as exc:
        raise LicenseError(f"private key unreadable: {path}") from exc
    try:
        key = serialization.load_pem_private_key(data, password=None)
    except ValueError as exc:
        raise LicenseError("private key PEM is invalid") from exc
    if not isinstance(key, Ed25519PrivateKey):
        raise LicenseError("private key must be Ed25519")
    return key


def utc_period(now: datetime | None = None) -> str:
    """Return YYYY-MM for the given UTC instant."""
    instant = now or datetime.now(UTC)
    if instant.tzinfo is None:
        instant = instant.replace(tzinfo=UTC)
    else:
        instant = instant.astimezone(UTC)
    return f"{instant.year:04d}-{instant.month:02d}"


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64url_decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    try:
        return base64.urlsafe_b64decode(text + padding)
    except Exception as exc:
        raise LicenseError("token is not valid base64url") from exc


def _canonical_payload(claims: dict[str, Any]) -> bytes:
    text = json.dumps(
        claims,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    return text.encode("utf-8")


def issue_token(
    private_key: Ed25519PrivateKey,
    *,
    period: str | None = None,
) -> str:
    """Create a signed wire token for the given period (issuer tooling)."""
    month = period or utc_period()
    if not _PERIOD_RE.match(month):
        raise LicenseError("period must be YYYY-MM")
    claims = {"type": LICENSE_TYPE, "tier": LICENSE_TIER, "period": month}
    payload = _canonical_payload(claims)
    signature = private_key.sign(payload)
    return f"{_b64url_encode(payload)}.{_b64url_encode(signature)}"


def format_license_message(token: str, *, period: str | None = None) -> str:
    """Format a Discord channel ② message body."""
    month = period or utc_period()
    return f"{MESSAGE_HEADER} {month}\n{token.strip()}"


def parse_license_message(text: str) -> tuple[str, str]:
    """Parse channel ② message into (period, token)."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) < 2:
        raise LicenseError("license message must have header and token lines")
    header = lines[0]
    prefix = f"{MESSAGE_HEADER} "
    if not header.startswith(prefix):
        raise LicenseError("license message header must start with TRADEPIT_LICENSE")
    period = header[len(prefix) :].strip()
    if not _PERIOD_RE.match(period):
        raise LicenseError("license message period must be YYYY-MM")
    token = lines[1].strip()
    if not token or " " in token:
        raise LicenseError("license token line is invalid")
    return period, token


def verify_token(
    token: str,
    *,
    public_key: Ed25519PublicKey | None = None,
    public_key_path: str | Path | None = None,
    now: datetime | None = None,
) -> LicenseClaims:
    """Verify a wire token and ensure its period matches the current UTC month."""
    raw = token.strip()
    if not raw or raw.count(".") != 1:
        raise LicenseError("token must be payload.signature")
    payload_b64, signature_b64 = raw.split(".", 1)
    payload = _b64url_decode(payload_b64)
    signature = _b64url_decode(signature_b64)
    key = public_key or load_public_key(public_key_path)
    try:
        key.verify(signature, payload)
    except InvalidSignature as exc:
        raise LicenseError("signature mismatch") from exc
    try:
        data = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise LicenseError("token payload is not JSON") from exc
    if not isinstance(data, dict):
        raise LicenseError("token payload must be an object")
    if data.get("type") != LICENSE_TYPE:
        raise LicenseError("token type must be tradepit.license")
    if data.get("tier") != LICENSE_TIER:
        raise LicenseError("token tier must be streamer")
    period = data.get("period")
    if not isinstance(period, str) or not _PERIOD_RE.match(period):
        raise LicenseError("token period must be YYYY-MM")
    current = utc_period(now)
    if period != current:
        raise LicenseError(f"token period {period} is not current month {current}")
    # Reject extra fields by re-canonicalizing expected claims only.
    expected = _canonical_payload(
        {"type": LICENSE_TYPE, "tier": LICENSE_TIER, "period": period}
    )
    if payload != expected:
        raise LicenseError("token payload must match canonical claims")
    return LicenseClaims(tier=LICENSE_TIER, period=period)


def evaluate_license(
    token: str | None,
    *,
    public_key_path: str | Path | None = None,
    now: datetime | None = None,
) -> LicenseStatus:
    """Return operator-safe status; never raises for empty/invalid tokens."""
    if token is None or not str(token).strip():
        return LicenseStatus(
            ok=False,
            trade_share_allowed=False,
            reason="missing",
        )
    try:
        claims = verify_token(
            str(token),
            public_key_path=public_key_path,
            now=now,
        )
    except LicenseError as exc:
        reason = str(exc)
        if "period" in reason and "current month" in reason:
            code = "expired"
        elif "signature" in reason:
            code = "invalid_signature"
        else:
            code = "invalid"
        return LicenseStatus(
            ok=False,
            trade_share_allowed=False,
            reason=code,
        )
    return LicenseStatus(
        ok=True,
        trade_share_allowed=True,
        reason="ok",
        period=claims.period,
        tier=claims.tier,
    )


def trade_share_allowed(status: LicenseStatus) -> bool:
    """Feature gate helper for shared trade actions."""
    return status.trade_share_allowed
