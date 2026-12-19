import json
import subprocess
import sys
from pathlib import Path

import pytest

from tradepit.core.stock_master import StockMasterError, load_stock_master
from tradepit.core.stock_master_csv import (
    decode_jpx_csv_bytes,
    stock_master_document_from_jpx_csv,
)

FIXTURE = Path(__file__).parent / "fixtures" / "jpx_listed_issues_sample.csv"
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "generate_stock_master.py"


def test_fixture_csv_builds_h1_document() -> None:
    document = stock_master_document_from_jpx_csv(FIXTURE.read_text(encoding="utf-8"))
    stocks = document["stocks"]

    assert document["version"] == 1
    assert stocks["7203"] == {
        "name": "トヨタ自動車",
        "sector": "輸送用機器",
        "group": "景気敏感・外需",
    }
    assert stocks["6758"]["group"] == "成長・情報通信"
    assert stocks["8306"]["group"] == "金融・金利敏感"
    assert stocks["2914"]["group"] == "内需・ディフェンシブ"
    assert stocks["1321"] == {
        "name": "NEXT FUNDS 日経225連動型上場投信",
        "sector": "ETF",
        "group": "ETF",
    }
    assert stocks["0914"]["sector"] == "水産・農林業"
    assert stocks["8951"]["sector"] == "不動産業"
    assert stocks["8951"]["group"] == "金融・金利敏感"
    assert "130A" not in stocks


def test_generated_document_loads_through_h1_reader(tmp_path: Path) -> None:
    document = stock_master_document_from_jpx_csv(FIXTURE.read_text(encoding="utf-8"))
    path = tmp_path / "stock_master.json"
    path.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
    master = load_stock_master(path)
    entry = master.lookup("7203")
    assert entry is not None
    assert entry.name == "トヨタ自動車"
    assert master.lookup("130A") is None
    short = master.lookup("914")
    assert short is not None
    assert short.code == "0914"


def test_missing_required_column_is_rejected() -> None:
    text = "コード,銘柄名\n7203,トヨタ自動車\n"
    with pytest.raises(StockMasterError, match="33業種区分"):
        stock_master_document_from_jpx_csv(text)


def test_unknown_sector_is_rejected() -> None:
    text = "コード,銘柄名,33業種区分\n7203,トヨタ自動車,未知業種\n"
    with pytest.raises(StockMasterError, match="unknown"):
        stock_master_document_from_jpx_csv(text)


def test_decode_cp932_bytes() -> None:
    text = "コード,銘柄名,33業種区分\n7203,トヨタ自動車,輸送用機器\n"
    decoded = decode_jpx_csv_bytes(text.encode("cp932"))
    document = stock_master_document_from_jpx_csv(decoded)
    assert document["stocks"]["7203"]["name"] == "トヨタ自動車"


def test_cli_writes_json_loadable_by_h1(tmp_path: Path) -> None:
    out = tmp_path / "generated.json"
    completed = subprocess.run(
        [sys.executable, str(SCRIPT), "--csv", str(FIXTURE), "--out", str(out)],
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stderr
    master = load_stock_master(out)
    entry = master.lookup("6758")
    assert entry is not None
    assert entry.group == "成長・情報通信"


def test_cli_missing_csv_returns_error(tmp_path: Path) -> None:
    missing = tmp_path / "missing.csv"
    completed = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--csv",
            str(missing),
            "--out",
            str(tmp_path / "out.json"),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 1
