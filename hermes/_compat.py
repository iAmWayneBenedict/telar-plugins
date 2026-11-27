"""The one place that touches Hermes internals.

Verified against NousResearch/hermes-agent `agent/memory_provider.py`. Outside Hermes (tests, `pip install`
checks) the same names fall back to small stand-ins, so the rest of the package never imports `agent.*`.
"""

from __future__ import annotations

import threading
from abc import ABC, abstractmethod
from typing import Any, Callable, Optional

try:  # pragma: no cover - exercised only inside Hermes
    from agent.memory_provider import MemoryProvider, spawn_context_thread
    IN_HERMES = True
except ImportError:
    IN_HERMES = False

    class MemoryProvider(ABC):  # type: ignore[no-redef]
        @property
        @abstractmethod
        def name(self) -> str: ...

        @abstractmethod
        def is_available(self) -> bool: ...

        @abstractmethod
        def initialize(self, session_id: str, **kwargs: Any) -> None: ...

        @abstractmethod
        def get_tool_schemas(self) -> list[dict[str, Any]]: ...

        def unavailable_reason(self) -> str:
            return ""

        def system_prompt_block(self) -> str:
            return ""

        def prefetch(self, query: str, *, session_id: str = "") -> str:
            return ""

        def sync_turn(self, user_content: str, assistant_content: str, *, session_id: str = "", messages: Optional[list] = None, **kwargs: Any) -> None:
            return None

        def handle_tool_call(self, tool_name: str, args: dict[str, Any], **kwargs: Any) -> str:
            raise NotImplementedError(tool_name)

        def shutdown(self) -> None:
            return None

        def on_session_end(self, messages: list) -> None:
            return None

        def on_memory_write(self, action: str, target: str, content: str, metadata: Optional[dict] = None) -> None:
            return None

        def get_config_schema(self) -> list[dict[str, Any]]:
            return []

        def save_config(self, values: dict[str, Any], hermes_home: str) -> None:
            return None

    def spawn_context_thread(target: Callable[..., Any], *, name: str, daemon: bool = True, args: tuple = (), kwargs: Optional[dict] = None) -> threading.Thread:  # type: ignore[misc]
        return threading.Thread(target=target, args=args, kwargs=kwargs, name=name, daemon=daemon)


def get_secret(name: str, environ: Optional[dict] = None) -> Optional[str]:
    """Hermes' profile-scoped secret (from the profile `.env`), or the environment outside Hermes."""
    try:
        from agent.secret_scope import get_secret as hermes_get_secret
    except ImportError:
        import os
        return (environ if environ is not None else os.environ).get(name) or None
    try:
        return hermes_get_secret(name) or None
    except Exception:  # multiplexed profile with no scope: fail closed, never fall back to os.environ
        return None


def working_directory() -> str:
    """The agent's working directory (session override first), or the process directory outside Hermes."""
    try:  # pragma: no cover - inside Hermes
        from agent.runtime_cwd import resolve_agent_cwd
        return str(resolve_agent_cwd())
    except Exception:
        import os
        return os.getcwd()


def hermes_home() -> Optional[str]:
    try:  # pragma: no cover - inside Hermes
        from hermes_constants import get_hermes_home
        return str(get_hermes_home())
    except Exception:
        import os
        return os.environ.get("HERMES_HOME") or None
