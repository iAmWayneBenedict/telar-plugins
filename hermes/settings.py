"""Plugin settings. Non-secret values come from (highest first) Hermes plugin settings
(`plugins.entries.telar.settings.*`), environment, `$HERMES_HOME/telar.json`, and, for the URL only,
`mcp_servers.telar.url` in `$HERMES_HOME/config.yaml`. The token is read only from Hermes' secret scope
or the environment (`TELAR_MCP_TOKEN`, normally set in the profile `.env`) and is never stored here."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping, Optional
from urllib.parse import urlsplit

from . import _compat

TOKEN_ENV = "TELAR_MCP_TOKEN"
CONFIG_FILE = "telar.json"
MAX_RECALL_TIMEOUT = 7.0  # Hermes cuts hooks off at 8 s
DEFAULT_SKIP_PLATFORMS = ("api_server",)  # Telar's own chat reaches Hermes through the API server platform, and gets page context from Telar


def _truthy(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return default if value is None else bool(value)


@dataclass(frozen=True)
class Settings:
    url: str = ""
    token: str = field(default="", repr=False)
    auto_save: bool = False
    note_recall: bool = False
    save_reminders: bool = False
    skip_platforms: tuple[str, ...] = DEFAULT_SKIP_PLATFORMS
    recall_timeout: float = 2.0

    @property
    def configured(self) -> bool:
        return bool(self.url and self.token)

    @property
    def base_url(self) -> str:
        """Scheme and host of the Telar server, for building note links."""
        parts = urlsplit(self.url)
        return f"{parts.scheme}://{parts.netloc}" if parts.scheme and parts.netloc else ""


def _http_url(value: Any) -> str:
    """Only http(s) URLs with a host are used; anything else (file:, ftp:, a bare word) counts as unset."""
    parts = urlsplit(value) if isinstance(value, str) else None
    return value if parts and parts.scheme in ("http", "https") and parts.netloc else ""


def _read_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def _config_yaml_url(home: Path) -> str:
    try:
        import yaml
        data = yaml.safe_load((home / "config.yaml").read_text(encoding="utf-8")) or {}
        url = data["mcp_servers"]["telar"]["url"]
    except Exception:
        return ""
    return url if isinstance(url, str) and "${" not in url else ""


def load_settings(home: Optional[str] = None, overrides: Optional[Mapping[str, Any]] = None, environ: Optional[Mapping[str, str]] = None) -> Settings:
    env = os.environ if environ is None else environ
    home_path = Path(home) if home else (Path(h) if (h := _compat.hermes_home()) else None)
    file_values = _read_json(home_path / CONFIG_FILE) if home_path else {}
    overrides = overrides or {}

    def pick(key: str, env_name: str) -> Any:
        for source in (overrides.get(key), env.get(env_name), file_values.get(key)):
            if source not in (None, ""):
                return source
        return None

    url = _http_url(pick("url", "TELAR_URL") or (_config_yaml_url(home_path) if home_path else ""))
    skip = pick("skip_platforms", "TELAR_SKIP_PLATFORMS") or DEFAULT_SKIP_PLATFORMS
    if isinstance(skip, str):
        skip = [part.strip() for part in skip.split(",")]
    try:
        timeout = min(max(float(pick("recall_timeout", "TELAR_RECALL_TIMEOUT") or 2.0), 0.1), MAX_RECALL_TIMEOUT)
    except (TypeError, ValueError):
        timeout = 2.0
    return Settings(
        url=url,
        token=_compat.get_secret(TOKEN_ENV, dict(env)) or "",
        auto_save=_truthy(pick("auto_save", "TELAR_AUTO_SAVE")),
        note_recall=_truthy(pick("note_recall", "TELAR_NOTE_RECALL")),
        save_reminders=_truthy(pick("save_reminders", "TELAR_SAVE_REMINDERS")),
        skip_platforms=tuple(str(item).lower() for item in skip if item),
        recall_timeout=timeout,
    )


def save_file_settings(home: str, values: Mapping[str, Any]) -> None:
    """Merge non-secret values into `$HERMES_HOME/telar.json` (used by `hermes memory setup`)."""
    path = Path(home) / CONFIG_FILE
    merged = _read_json(path)
    merged.update({k: v for k, v in values.items() if k in {"url", "auto_save", "note_recall", "save_reminders"} and v is not None})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(merged, indent=2), encoding="utf-8")
