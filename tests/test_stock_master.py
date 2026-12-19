from pathlib import Path

import pytest

from tradepit.core.stock_master import (
    StockMasterError,
    load_stock_master,
    normalize_stock_code,
    parse_stock_master,
)


def test_load_bundled_stock_master_known_code() -> None:
    master = load_stock_master()
    entry = master.lookup("7203")
    assert entry is not None
    assert entry.code == "7203"
    assert entry.name == "トヨタ自動車"
    assert entry.sector == "輸送用機器"
    assert entry.group == "景気敏感・外需"


def test_lookup_normalizes_shorter_numeric_codes(tmp_path: Path) -> None:
    path = tmp_path / "master.json"
    path.write_text(
        (
            '{"version":1,"stocks":{"0914":{"name":"例",'
            '"sector":"食料品","group":"内需・ディフェンシブ"}}}'
        ),
        encoding="utf-8",
    )
    master = load_stock_master(path)
    entry = master.lookup("914")
    assert entry is not None
    assert entry.code == "0914"


@pytest.mark.parametrize(
    "code",
    ["9999", "0000", "not-a-code", "", "12345"],
)
def test_lookup_unknown_or_invalid_code_returns_none(code: str) -> None:
    master = load_stock_master()
    assert master.lookup(code) is None


def test_normalize_stock_code() -> None:
    assert normalize_stock_code("7203") == "7203"
    assert normalize_stock_code(" 803 ") == "0803"
    assert normalize_stock_code(7203) is None
    assert normalize_stock_code("abcd") is None


def test_parse_stock_master_rejects_invalid_group() -> None:
    document = {
        "version": 1,
        "stocks": {
            "1234": {
                "name": "Example",
                "sector": "食料品",
                "group": "不明分野",
            }
        },
    }
    with pytest.raises(StockMasterError, match="group"):
        parse_stock_master(document)


def test_load_stock_master_missing_file(tmp_path: Path) -> None:
    missing = tmp_path / "missing.json"
    with pytest.raises(StockMasterError, match="not found"):
        load_stock_master(missing)


def test_load_stock_master_invalid_json(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(StockMasterError, match="invalid"):
        load_stock_master(bad)


def test_to_dict_round_trip_fields() -> None:
    master = load_stock_master()
    entry = master.lookup("8306")
    assert entry is not None
    data = entry.to_dict()
    assert data == {
        "code": "8306",
        "name": "三菱UFJフィナンシャル・グループ",
        "sector": "銀行業",
        "group": "金融・金利敏感",
    }
