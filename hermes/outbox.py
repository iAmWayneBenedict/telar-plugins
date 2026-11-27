"""AP17 offline outbox for Hermes.

All outbox behaviour (limits, `0600` files, the local secret scan, locking, flush and acknowledgment rules)
lives in `outbox_script.py`, a generated copy of the Claude Code and Codex plugin's `scripts/outbox`. This
module only points it at this profile and captures Hermes' failed writes.

The script keeps its configuration in module globals, so every operation loads a fresh module instance:
two Hermes profiles in one gateway process never share a URL, token or queue."""

from __future__ import annotations

import importlib.util
import json
import logging
import os
from pathlib import Path
from typing import Any, Callable, Optional

from . import _compat
from .settings import Settings

logger = logging.getLogger(__name__)

SCRIPT = Path(__file__).with_name("outbox_script.py")
DIRECTORY = "telar-outbox"  # under the profile's HERMES_HOME
_WRITE_TOOLS = ("save_memory", "save_memories", "save_checkpoint", "finish_checkpoint", "save_decision")
HOOK_TOOLS = {f"mcp__telar__{name}": name for name in _WRITE_TOOLS}
# Hermes' own wording (tools/mcp_tool_handlers.py) when a call could not reach the server. Anything else,
# including a refused approval, an interrupt, or an answer from Telar, is never queued.
_TRANSPORT_ERRORS = ("is unreachable after", "is not connected", "transport is down", "MCP call failed")
MAX_SESSIONS = 64


class Outbox:
    def __init__(self, settings: Settings, home: str) -> None:
        self._url = settings.url.rstrip("/").removesuffix("/mcp")
        self._token = settings.token
        self.directory = Path(home).absolute() / DIRECTORY

    @classmethod
    def create(cls, settings: Settings, home: Optional[str] = None) -> "Optional[Outbox]":
        home = home or _compat.hermes_home()
        return cls(settings, str(home)) if settings.configured and home else None

    def _load(self) -> Any:
        spec = importlib.util.spec_from_file_location("telar_hermes._outbox_instance", SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)  # raises where the script cannot run (no fcntl on Windows)
        module.DATA, module.URL, module.TOKEN = self.directory, self._url, self._token
        return module

    def unreachable(self) -> bool:
        """The script hook's test: no answer, or a server error. A reachable Telar is never queued for."""
        try:
            status, _ = self._load().request("/api/capabilities", timeout=1)
        except Exception:
            return False
        return not status or status >= 500

    def add(self, tool: str, arguments: Any, session_id: str, cwd: str) -> Optional[str]:
        """None when queued, else why not. Any failure to scan or write means nothing is queued."""
        try:
            return self._load().add({"tool": tool, "arguments": arguments, "session_id": session_id, "cwd": cwd})
        except Exception as error:
            logger.debug("telar outbox add failed: %s", type(error).__name__)
            return "unable to access or validate the outbox"

    def flush(self) -> None:
        try:
            if not (self.directory / "outbox.jsonl").exists():
                return
            module = self._load()
            module.request = _without_unknown_project(module.request)
            module.flush()
        except Exception as error:
            logger.debug("telar outbox flush failed: %s", type(error).__name__)

    def flush_in_background(self) -> None:
        """Never delays session start. A flush cut off by exit resends later (at least once)."""
        _compat.spawn_context_thread(self.flush, name="telar-outbox").start()


def _not_found(text: str) -> bool:
    try:
        if text.lstrip().startswith("data:"):
            text = next(line[5:].strip() for line in text.splitlines() if line.startswith("data:"))
        content = json.loads(text)["result"]["structuredContent"]
        return "not_found" in (content.get("code"), (content.get("error") or {}).get("code"))
    except (ValueError, KeyError, TypeError, AttributeError, StopIteration):
        return False


def _without_unknown_project(request: Callable) -> Callable:
    """The provider's online rule: a project Telar has no folder for has no per-project switch, so save
    without it instead of letting `not_found` discard the fact."""

    def send(path: str, body: Optional[bytes] = None, timeout: float = 2) -> "tuple[int, str]":
        status, text = request(path, body, timeout)
        if path == "/mcp/" and body and status == 200 and _not_found(text):
            payload = json.loads(body)
            params = payload["params"]
            if params["name"] == "save_memory" and params["arguments"].pop("project", None):
                return request(path, json.dumps(payload).encode(), timeout)
        return status, text

    return send


class OutboxHooks:
    """General-plugin hooks: flush at session start, and queue a Telar MCP write that never got through.
    Hermes only reaches `post_tool_call` for tools it loaded, so a server that was down when Hermes
    connected offers no Telar tools and nothing to capture."""

    def __init__(self, load_settings: Callable[[], Settings], origin: Callable[[str], str]) -> None:
        self._load_settings, self._origin = load_settings, origin
        self._platforms: dict[str, str] = {}

    def on_session_start(self, session_id: str = "", platform: str = "", **kwargs: Any) -> None:
        try:
            if len(self._platforms) >= MAX_SESSIONS:
                self._platforms.pop(next(iter(self._platforms)))
            self._platforms[session_id] = platform
            outbox = Outbox.create(self._load_settings())
            if outbox:
                outbox.flush_in_background()
        except Exception:  # a hook must never break the session
            logger.debug("telar outbox session start failed", exc_info=True)

    def post_tool_call(self, tool_name: str = "", args: Any = None, result: Any = None, session_id: str = "", status: str = "", error_message: Any = None, **kwargs: Any) -> None:
        try:
            tool = HOOK_TOOLS.get(tool_name)
            if not tool or status != "error" or not isinstance(args, dict):
                return
            message = str(error_message or result or "")
            if not any(marker in message for marker in _TRANSPORT_ERRORS):
                return
            outbox = Outbox.create(self._load_settings())
            if not outbox or not outbox.unreachable():
                return
            arguments = dict(args)
            if tool in ("save_memory", "save_memories"):
                arguments.setdefault("origin", self._origin(self._platforms.get(session_id, "")))
            outbox.add(tool, arguments, session_id, _compat.working_directory())
        except Exception:
            logger.debug("telar outbox capture failed", exc_info=True)
