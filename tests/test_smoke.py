import tradepit
from tradepit.config import load_settings
from tradepit.integrations.chat.dummy import DummyChatSource
from tradepit.integrations.chat.protocol import ChatSource
from tradepit.logging_config import configure_logging


def test_package_import() -> None:
    assert tradepit is not None
    assert tradepit.__version__


def test_load_settings_defaults() -> None:
    settings = load_settings()
    assert settings.port == 8080
    assert settings.host
    assert settings.chat_source == "dummy"
    assert settings.api_url.startswith("http")
    assert settings.obs_disclaimer_source == "Disclaimer"
    assert settings.settlement_pnl_min == -500_000
    assert settings.settlement_pnl_max == 500_000
    assert settings.settlement_cooldown_sec == 5.0


def test_dummy_chat_source_satisfies_protocol() -> None:
    source: ChatSource = DummyChatSource("http://127.0.0.1:8080", 1.0)
    assert source.name == "dummy"


def test_configure_logging_accepts_level() -> None:
    configure_logging("DEBUG")
    configure_logging("not-a-level")
