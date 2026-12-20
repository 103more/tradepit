"""OBS WebSocket client helpers."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import urlparse, urlunparse

from tradepit.core.obs_command import ObsCommand

_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
DOCKER_HOST_GATEWAY = "host.docker.internal"


class ObsClientError(RuntimeError):
    """Raised when OBS WebSocket operations fail."""


@dataclass(frozen=True, slots=True)
class ObsConnectionConfig:
    """Parsed OBS WebSocket connection settings."""

    host: str
    port: int
    password: str
    scene: str


def parse_obs_ws_url(url: str) -> tuple[str, int]:
    """Parse host/port from a ws:// or wss:// URL."""
    parsed = urlparse(url)
    if parsed.scheme not in {"ws", "wss"}:
        raise ObsClientError(f"unsupported OBS WebSocket URL scheme: {url!r}")
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or 4455
    return host, port


def running_in_container() -> bool:
    """Return True when the process is inside Docker or Podman."""
    return Path("/.dockerenv").exists() or Path("/run/.containerenv").exists()


def resolve_obs_ws_url(url: str, *, in_container: bool | None = None) -> str:
    """Point loopback OBS URLs at the Docker host when running in a container.

    Host OBS Studio is not reachable at 127.0.0.1 from inside the container.
    Custom non-loopback URLs are left unchanged.
    """
    parsed = urlparse(url)
    if parsed.scheme not in {"ws", "wss"}:
        raise ObsClientError(f"unsupported OBS WebSocket URL scheme: {url!r}")
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or 4455
    use_container = running_in_container() if in_container is None else in_container
    if use_container and host.lower() in _LOOPBACK_HOSTS:
        host = DOCKER_HOST_GATEWAY
    if ":" in host and not host.startswith("["):
        netloc = f"[{host}]:{port}"
    else:
        netloc = f"{host}:{port}"
    return urlunparse((parsed.scheme, netloc, parsed.path, "", parsed.query, ""))


class ObsRequestClient(Protocol):
    """Minimal protocol for the OBS request client."""

    def set_input_settings(
        self, name: str, settings: dict[str, Any], overlay: bool = True
    ) -> Any: ...

    def get_current_program_scene(self) -> Any: ...

    def get_scene_item_id(self, scene_name: str, source_name: str) -> Any: ...

    def set_scene_item_enabled(
        self, scene_name: str, item_id: int, enabled: bool
    ) -> Any: ...

    def set_current_program_scene(self, name: str) -> Any: ...


def connect_obs_client(config: ObsConnectionConfig) -> ObsRequestClient:
    """Create a connected OBS request client."""
    import obsws_python as obs

    try:
        return obs.ReqClient(
            host=config.host,
            port=config.port,
            password=config.password,
            timeout=5,
        )
    except Exception as exc:  # noqa: BLE001 - library raises varied errors
        raise ObsClientError(f"failed to connect to OBS WebSocket: {exc}") from exc


def _program_scene_name(client: ObsRequestClient, configured: str) -> str:
    if configured:
        return configured
    response = client.get_current_program_scene()
    name = getattr(response, "current_program_scene_name", None) or getattr(
        response, "scene_name", None
    )
    if not isinstance(name, str) or not name:
        raise ObsClientError("could not determine current OBS program scene")
    return name


def _scene_item_id(client: ObsRequestClient, scene_name: str, source_name: str) -> int:
    response = client.get_scene_item_id(scene_name, source_name)
    item_id = getattr(response, "scene_item_id", None)
    if not isinstance(item_id, int):
        raise ObsClientError(
            f"could not resolve scene item id for source {source_name!r} "
            f"in scene {scene_name!r}"
        )
    return item_id


def apply_obs_command(
    client: ObsRequestClient,
    command: ObsCommand,
    *,
    scene_name: str = "",
) -> None:
    """Map a high-level obs.command onto OBS WebSocket requests."""
    if command.action == "text.set":
        if not command.target:
            raise ObsClientError("text.set requires target source name")
        text = command.payload.get("text")
        if not isinstance(text, str):
            raise ObsClientError("text.set payload.text must be a string")
        client.set_input_settings(command.target, {"text": text}, True)
        return

    if command.action in {"source.show", "source.hide"}:
        if not command.target:
            raise ObsClientError(f"{command.action} requires target source name")
        scene = _program_scene_name(client, scene_name)
        item_id = _scene_item_id(client, scene, command.target)
        client.set_scene_item_enabled(scene, item_id, command.action == "source.show")
        return

    if command.action == "scene.switch":
        if not command.target:
            raise ObsClientError("scene.switch requires target scene name")
        client.set_current_program_scene(command.target)
        return

    raise ObsClientError(f"unsupported OBS action: {command.action}")
