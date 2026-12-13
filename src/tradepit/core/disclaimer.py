"""Disclaimer text loading and OBS command generation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from tradepit.core.obs_command import ObsCommand, make_obs_command

OCCASIONS = frozenset({"stream_start", "stream_end", "lunch_break"})


class DisclaimerError(ValueError):
    """Raised when disclaimer content or requests are invalid."""


@dataclass(frozen=True, slots=True)
class DisclaimerDocument:
    """Parsed disclaimer document."""

    title: str
    body: str

    @property
    def text(self) -> str:
        """Full overlay text including title."""
        return f"{self.title}\n\n{self.body}".strip()


def resolve_disclaimer_path(configured: str = "") -> Path:
    """Resolve the disclaimer markdown path from config or known locations."""
    if configured:
        return Path(configured)

    candidates = (
        Path.cwd() / "content" / "disclaimer.md",
        Path("/app/content/disclaimer.md"),
        Path(__file__).resolve().parents[3] / "content" / "disclaimer.md",
    )
    for path in candidates:
        if path.is_file():
            return path
    return candidates[0]


def load_disclaimer(path: str | Path | None = None) -> DisclaimerDocument:
    """Load disclaimer markdown from disk."""
    file_path = Path(path) if path else resolve_disclaimer_path()
    if not file_path.is_file():
        raise DisclaimerError(f"disclaimer file not found: {file_path}")

    raw = file_path.read_text(encoding="utf-8").strip()
    if not raw:
        raise DisclaimerError("disclaimer file is empty")

    lines = raw.splitlines()
    if lines[0].startswith("# "):
        title = lines[0][2:].strip()
        body = "\n".join(lines[1:]).strip()
    else:
        title = "免責事項"
        body = raw

    if not body:
        raise DisclaimerError("disclaimer body is empty")
    return DisclaimerDocument(title=title, body=body)


def parse_occasion(value: object) -> str:
    """Validate a disclaimer occasion value."""
    if not isinstance(value, str) or value not in OCCASIONS:
        raise DisclaimerError(f"occasion must be one of {sorted(OCCASIONS)}")
    return value


def build_show_commands(
    document: DisclaimerDocument,
    *,
    source_name: str,
    occasion: str,
) -> list[ObsCommand]:
    """Create OBS commands that set disclaimer text and show the source."""
    occasion = parse_occasion(occasion)
    if not source_name:
        raise DisclaimerError("OBS disclaimer source name is empty")

    text_set = make_obs_command(
        "text.set",
        target=source_name,
        payload={"text": document.text, "occasion": occasion},
    )
    source_show = make_obs_command(
        "source.show",
        target=source_name,
        payload={"occasion": occasion},
    )
    return [text_set, source_show]


def build_hide_commands(*, source_name: str) -> list[ObsCommand]:
    """Create OBS commands that hide the disclaimer source."""
    if not source_name:
        raise DisclaimerError("OBS disclaimer source name is empty")
    return [make_obs_command("source.hide", target=source_name)]
