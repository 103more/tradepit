from tradepit.core.http_error import http_error


def test_http_error_code_only() -> None:
    assert http_error("not_found") == {"error": "not_found"}


def test_http_error_with_detail() -> None:
    assert http_error("invalid_json", "boom") == {
        "error": "invalid_json",
        "detail": "boom",
    }


def test_http_error_rejects_empty_code() -> None:
    try:
        http_error("  ")
    except ValueError:
        return
    raise AssertionError("expected ValueError")
