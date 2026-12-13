"""OBS WebSocket integration adapter."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

from tradepit.config import load_settings
from tradepit.core.obs_command import ObsCommandError, obs_command_from_dict
from tradepit.integrations.obs.client import (
    ObsClientError,
    ObsConnectionConfig,
    apply_obs_command,
    connect_obs_client,
    parse_obs_ws_url,
)


def _fetch_commands(api_url: str) -> list[dict[str, object]]:
    request = urllib.request.Request(
        f"{api_url}/v1/obs/commands",
        method="GET",
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        payload = json.loads(response.read().decode("utf-8"))
    commands = payload.get("commands", [])
    if not isinstance(commands, list):
        return []
    return [item for item in commands if isinstance(item, dict)]


def run() -> None:
    """Poll API for OBS commands and apply them over OBS WebSocket."""
    settings = load_settings()
    host, port = parse_obs_ws_url(settings.obs_ws_url)
    config = ObsConnectionConfig(
        host=host,
        port=port,
        password=settings.obs_ws_password,
        scene=settings.obs_scene,
    )
    print(
        f"tradepit-obs connecting to ws://{host}:{port} "
        f"(password set={bool(settings.obs_ws_password)}, "
        f"scene={settings.obs_scene or 'current'})"
    )

    client = None
    seen: set[str] = set()
    try:
        while True:
            if client is None:
                try:
                    client = connect_obs_client(config)
                    print("tradepit-obs connected to OBS WebSocket")
                except ObsClientError as exc:
                    print(f"obs connect failed: {exc}")
                    time.sleep(max(settings.chat_interval_sec, 1.0))
                    continue

            try:
                commands = _fetch_commands(settings.api_url)
                for raw in commands:
                    try:
                        command = obs_command_from_dict(raw)
                    except ObsCommandError as exc:
                        print(f"skip invalid obs.command: {exc}")
                        continue
                    if command.id in seen:
                        continue
                    try:
                        apply_obs_command(client, command, scene_name=config.scene)
                    except ObsClientError as exc:
                        print(f"obs apply failed id={command.id}: {exc}")
                        client = None
                        break
                    seen.add(command.id)
                    print(
                        f"applied obs.command action={command.action} "
                        f"target={command.target!r} id={command.id}"
                    )
            except urllib.error.URLError as exc:
                print(f"obs poll failed: {exc}")
            time.sleep(max(settings.chat_interval_sec, 1.0))
    except KeyboardInterrupt:
        return
