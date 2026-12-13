#!/usr/bin/env python3
"""Issue a monthly TradePit license message for Discord channel ②.

Requires a local Ed25519 private key (never commit it):

  set TRADEPIT_LICENSE_PRIVATE_KEY_PATH=scripts/.license_private_key.pem
  uv run python scripts/issue_license.py
  uv run python scripts/issue_license.py --period 2026-04
"""

from __future__ import annotations

import argparse
import os
import sys

from tradepit.core.license import (
    LicenseError,
    format_license_message,
    issue_token,
    load_private_key,
    utc_period,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Issue TradePit monthly license")
    parser.add_argument(
        "--period",
        default="",
        help="YYYY-MM (default: current UTC month)",
    )
    parser.add_argument(
        "--private-key",
        default=os.environ.get("TRADEPIT_LICENSE_PRIVATE_KEY_PATH", ""),
        help="Path to Ed25519 private key PEM",
    )
    args = parser.parse_args(argv)
    if not args.private_key:
        print(
            "error: set TRADEPIT_LICENSE_PRIVATE_KEY_PATH or pass --private-key",
            file=sys.stderr,
        )
        return 2
    period = args.period or utc_period()
    try:
        key = load_private_key(args.private_key)
        token = issue_token(key, period=period)
        print(format_license_message(token, period=period))
    except LicenseError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
