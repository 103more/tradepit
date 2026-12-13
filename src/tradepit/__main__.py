"""CLI entry point for TradePit services."""

from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> None:
    """Run a TradePit service role selected via CLI."""
    parser = argparse.ArgumentParser(
        prog="tradepit", description="TradePit service runner"
    )
    parser.add_argument(
        "service",
        nargs="?",
        choices=("api", "chat", "obs"),
        default="api",
        help="Service role to start (default: api)",
    )
    args = parser.parse_args(argv)

    if args.service == "api":
        from tradepit.api import run

        run()
    elif args.service == "chat":
        from tradepit.integrations.youtube import run

        run()
    elif args.service == "obs":
        from tradepit.integrations.obs import run

        run()
    else:
        parser.error(f"unknown service: {args.service}")
        sys.exit(2)


if __name__ == "__main__":
    main()
