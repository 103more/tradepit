from pathlib import Path

import pytest

from tradepit.core.disclaimer import (
    DisclaimerError,
    build_hide_commands,
    build_show_commands,
    load_disclaimer,
    parse_occasion,
)


def test_load_bundled_disclaimer() -> None:
    document = load_disclaimer()
    assert "免責事項" in document.title
    assert "投資助言" in document.body
    assert document.title in document.text


def test_parse_occasion_accepts_known_values() -> None:
    assert parse_occasion("stream_start") == "stream_start"
    assert parse_occasion("lunch_break") == "lunch_break"


def test_parse_occasion_rejects_unknown() -> None:
    with pytest.raises(DisclaimerError, match="occasion"):
        parse_occasion("commercial_break")


def test_build_show_and_hide_commands() -> None:
    document = load_disclaimer()
    show = build_show_commands(
        document, source_name="Disclaimer", occasion="stream_start"
    )
    assert [command.action for command in show] == ["text.set", "source.show"]
    assert show[0].target == "Disclaimer"
    assert show[0].payload["text"] == document.text
    assert show[0].payload["occasion"] == "stream_start"

    hide = build_hide_commands(source_name="Disclaimer")
    assert len(hide) == 1
    assert hide[0].action == "source.hide"
    assert hide[0].target == "Disclaimer"


def test_load_disclaimer_missing_file(tmp_path: Path) -> None:
    missing = tmp_path / "missing.md"
    with pytest.raises(DisclaimerError, match="not found"):
        load_disclaimer(missing)
