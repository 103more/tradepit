"""OBS WebSocket integration adapter (command polling skeleton)."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

from tradepit.config import load_settings
from tradepit.core.obs_command import ObsCommandError, obs_command_from_dict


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
    """Poll API for OBS commands and log them (WebSocket send comes later)."""
    settings = load_settings()
    password_set = bool(settings.obs_ws_password)
    print(
        f"tradepit-obs polling {settings.api_url}/v1/obs/commands "
        f"(ws target={settings.obs_ws_url}, password set={password_set})"
    )
    seen: set[str] = set()
    try:
        while True:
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
                    seen.add(command.id)
                    print(
                        f"obs.command action={command.action} "
                        f"target={command.target!r} id={command.id}"
                    )
            except urllib.error.URLError as exc:
                print(f"obs poll failed: {exc}")
            time.sleep(max(settings.chat_interval_sec, 1.0))
    except KeyboardInterrupt:
        return
