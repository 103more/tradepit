"""OBS WebSocket integration adapter."""

from __future__ import annotations

import json
import logging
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
    resolve_obs_ws_url,
)
from tradepit.logging_config import configure_logging

logger = logging.getLogger("tradepit.obs")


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


def _ack_commands(api_url: str, ids: list[str]) -> None:
    if not ids:
        return
    data = json.dumps({"ids": ids}).encode("utf-8")
    request = urllib.request.Request(
        f"{api_url}/v1/obs/commands/ack",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        response.read()


def run() -> None:
    """Poll API for OBS commands and apply them over OBS WebSocket."""
    settings = load_settings()
    configure_logging(settings.log_level)
    obs_ws_url = resolve_obs_ws_url(settings.obs_ws_url)
    host, port = parse_obs_ws_url(obs_ws_url)
    config = ObsConnectionConfig(
        host=host,
        port=port,
        password=settings.obs_ws_password,
        scene=settings.obs_scene,
    )
    logger.info(
        "connecting to ws://%s:%s (password set=%s, scene=%s)",
        host,
        port,
        bool(settings.obs_ws_password),
        settings.obs_scene or "current",
    )

    client = None
    try:
        while True:
            if client is None:
                try:
                    client = connect_obs_client(config)
                    logger.info("connected to OBS WebSocket")
                except ObsClientError as exc:
                    logger.warning("obs connect failed: %s", exc)
                    time.sleep(max(settings.chat_interval_sec, 1.0))
                    continue

            try:
                commands = _fetch_commands(settings.api_url)
                applied_ids: list[str] = []
                for raw in commands:
                    try:
                        command = obs_command_from_dict(raw)
                    except ObsCommandError as exc:
                        logger.warning("skip invalid obs.command: %s", exc)
                        continue
                    try:
                        apply_obs_command(client, command, scene_name=config.scene)
                    except ObsClientError as exc:
                        logger.error("obs apply failed id=%s: %s", command.id, exc)
                        if applied_ids:
                            try:
                                _ack_commands(settings.api_url, applied_ids)
                            except urllib.error.URLError as ack_exc:
                                logger.warning("obs ack failed: %s", ack_exc)
                        client = None
                        break
                    applied_ids.append(command.id)
                    logger.info(
                        "applied obs.command action=%s target=%r id=%s",
                        command.action,
                        command.target,
                        command.id,
                    )
                else:
                    if applied_ids:
                        try:
                            _ack_commands(settings.api_url, applied_ids)
                        except urllib.error.URLError as ack_exc:
                            logger.warning("obs ack failed: %s", ack_exc)
            except urllib.error.URLError as exc:
                logger.warning("obs poll failed: %s", exc)
            time.sleep(max(settings.chat_interval_sec, 1.0))
    except KeyboardInterrupt:
        return
