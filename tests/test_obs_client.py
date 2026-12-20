from types import SimpleNamespace

import pytest

from tradepit.core.obs_command import make_obs_command
from tradepit.integrations.obs.client import (
    ObsClientError,
    apply_obs_command,
    parse_obs_ws_url,
    resolve_obs_ws_url,
)


class FakeObsClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple, dict]] = []

    def set_input_settings(self, name, settings, overlay=True):
        self.calls.append(("set_input_settings", (name, settings, overlay), {}))

    def get_current_program_scene(self):
        return SimpleNamespace(current_program_scene_name="Main")

    def get_scene_item_id(self, scene_name, source_name):
        self.calls.append(("get_scene_item_id", (scene_name, source_name), {}))
        return SimpleNamespace(scene_item_id=7)

    def set_scene_item_enabled(self, scene_name, item_id, enabled):
        self.calls.append(
            ("set_scene_item_enabled", (scene_name, item_id, enabled), {})
        )

    def set_current_program_scene(self, name):
        self.calls.append(("set_current_program_scene", (name,), {}))


def test_parse_obs_ws_url() -> None:
    assert parse_obs_ws_url("ws://127.0.0.1:4455") == ("127.0.0.1", 4455)
    assert parse_obs_ws_url("ws://localhost") == ("localhost", 4455)
    assert parse_obs_ws_url("ws://host.docker.internal:4455") == (
        "host.docker.internal",
        4455,
    )


def test_parse_obs_ws_url_rejects_http() -> None:
    with pytest.raises(ObsClientError, match="scheme"):
        parse_obs_ws_url("http://127.0.0.1:4455")


def test_resolve_obs_ws_url_rewrites_loopback_in_container() -> None:
    assert (
        resolve_obs_ws_url("ws://127.0.0.1:4455", in_container=True)
        == "ws://host.docker.internal:4455"
    )
    assert (
        resolve_obs_ws_url("ws://localhost:4455", in_container=True)
        == "ws://host.docker.internal:4455"
    )
    assert (
        resolve_obs_ws_url("wss://127.0.0.1:4455", in_container=True)
        == "wss://host.docker.internal:4455"
    )


def test_resolve_obs_ws_url_keeps_loopback_on_host() -> None:
    assert (
        resolve_obs_ws_url("ws://127.0.0.1:4455", in_container=False)
        == "ws://127.0.0.1:4455"
    )


def test_resolve_obs_ws_url_keeps_custom_host_in_container() -> None:
    assert (
        resolve_obs_ws_url("ws://obs.example:4455", in_container=True)
        == "ws://obs.example:4455"
    )
    assert (
        resolve_obs_ws_url("ws://host.docker.internal:4455", in_container=True)
        == "ws://host.docker.internal:4455"
    )


def test_apply_text_set() -> None:
    client = FakeObsClient()
    command = make_obs_command(
        "text.set", target="Disclaimer", payload={"text": "hello"}
    )
    apply_obs_command(client, command)
    assert client.calls[0][0] == "set_input_settings"
    assert client.calls[0][1] == ("Disclaimer", {"text": "hello"}, True)


def test_apply_source_show_uses_current_scene() -> None:
    client = FakeObsClient()
    command = make_obs_command("source.show", target="Disclaimer")
    apply_obs_command(client, command)
    assert ("get_scene_item_id", ("Main", "Disclaimer"), {}) in client.calls
    assert ("set_scene_item_enabled", ("Main", 7, True), {}) in client.calls


def test_apply_source_hide_uses_configured_scene() -> None:
    client = FakeObsClient()
    command = make_obs_command("source.hide", target="Disclaimer")
    apply_obs_command(client, command, scene_name="Talk")
    assert ("get_scene_item_id", ("Talk", "Disclaimer"), {}) in client.calls
    assert ("set_scene_item_enabled", ("Talk", 7, False), {}) in client.calls


def test_apply_scene_switch() -> None:
    client = FakeObsClient()
    command = make_obs_command("scene.switch", target="Break")
    apply_obs_command(client, command)
    assert client.calls[-1] == ("set_current_program_scene", ("Break",), {})
