#!/usr/bin/env python3
"""Generate content/stock_master.json from an operator-supplied JPX CSV.

The operator downloads 東証上場銘柄一覧 from JPX, exports it to CSV, and
passes that path. Do not commit the downloaded file.

  uv run python scripts/generate_stock_master.py --csv path/to/jpx.csv
  uv run python scripts/generate_stock_master.py --csv path/to/jpx.csv \\
      --out content/stock_master.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from tradepit.core.stock_master import StockMasterError, load_stock_master
from tradepit.core.stock_master_csv import (
    decode_jpx_csv_bytes,
    stock_master_document_from_jpx_csv,
)

_DEFAULT_OUT = Path("content") / "stock_master.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate stock_master.json from a JPX listed-issues CSV"
    )
    parser.add_argument(
        "--csv",
        required=True,
        help="Path to the operator-supplied JPX CSV",
    )
    parser.add_argument(
        "--out",
        default=str(_DEFAULT_OUT),
        help="Output JSON path (default: content/stock_master.json)",
    )
    parser.add_argument(
        "--encoding",
        default="",
        help="CSV encoding (default: try UTF-8, then CP932)",
    )
    args = parser.parse_args(argv)

    csv_path = Path(args.csv)
    out_path = Path(args.out)
    if not csv_path.is_file():
        print(f"error: JPX CSV not found: {csv_path}", file=sys.stderr)
        return 1

    try:
        raw = csv_path.read_bytes()
        text = raw.decode(args.encoding) if args.encoding else decode_jpx_csv_bytes(raw)
        document = stock_master_document_from_jpx_csv(text)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(document, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        load_stock_master(out_path)
    except (OSError, UnicodeDecodeError, StockMasterError, LookupError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(f"wrote {len(document['stocks'])} stocks to {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
