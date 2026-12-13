import tradepit
from tradepit.config import load_settings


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
