"""Telar plugin for Hermes Agent.

`register(ctx)` runs in two loaders. The general plugin loader (after `hermes plugins enable telar`) adds the opt-in
note-recall hook, the offline outbox hooks (see `outbox.py`) and the nightly memory cleanup (see `consolidation.py`).
The memory provider loader (`memory.provider: telar`) captures the provider (see `memory.py`). `hermes telar` comes
from `cli.py`."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from . import _compat, consolidation
from .cli import handle, setup_argparse
from .memory import origin_for_platform
from .note_recall import NoteRecallHook
from .outbox import DIRECTORY, OutboxHooks
from .project import resolve as resolve_project
from .save_reminders import SaveReminders
from .settings import load_settings
from .version import INTEGRATION_VERSION

__version__ = INTEGRATION_VERSION
_OPTIONS = ("url", "auto_save", "note_recall", "save_reminders", "skip_platforms", "recall_timeout")


def _silenced(session_id: str) -> bool:
    """Save reminders stay silent in an incognito session (the outbox's marker, since Hermes has no incognito command)
    and in a repository with memory turned off, or with no usable project."""
    home = _compat.hermes_home()
    if home and re.fullmatch(r"[A-Za-z0-9_-]+", session_id or "") and (Path(home) / DIRECTORY / "incognito" / session_id).exists():
        return True
    project, memory_off = resolve_project(_compat.working_directory(), dict(os.environ))
    return memory_off or not project


def register(ctx: Any) -> None:
    def overrides() -> dict:
        get = getattr(ctx, "get_config", None)
        return {key: value for key in _OPTIONS if get and (value := get(key)) is not None}

    consolidation.register(ctx, lambda: load_settings(overrides=overrides()))
    recall = NoteRecallHook(lambda: load_settings(overrides=overrides()))
    reminders = SaveReminders(lambda: load_settings(overrides=overrides()).save_reminders, _silenced)
    outbox = OutboxHooks(lambda: load_settings(overrides=overrides()), origin_for_platform)

    def before_llm_call(**kwargs: Any) -> "str | None":
        # One pre_llm_call hook serves both: note recall's text and a due save reminder are joined into one context block.
        texts = [text for text in (reminders.before_turn(**kwargs), recall(**kwargs)) if text]
        return "\n\n".join(texts) or None

    def after_tool_call(**kwargs: Any) -> None:
        reminders.after_tool(**kwargs)
        outbox.post_tool_call(**kwargs)

    ctx.register_hook("pre_llm_call", before_llm_call)
    ctx.register_hook("on_session_start", outbox.on_session_start)
    ctx.register_hook("post_tool_call", after_tool_call)
    ctx.register_cli_command(
        name="telar",
        help="Telar workspace: status, doctor and repository link",
        setup_fn=setup_argparse,
        handler_fn=lambda args: handle(args, load_settings(overrides=overrides())),
    )

# Public export: one directory plugin serves both entry points. The general loader and the memory loader
# each call register(ctx). register_memory_provider is inert in the general context and captures the
# provider in the memory context.
from .memory import register as _register_memory_provider  # noqa: E402

_register_general_plugin = register


def register(ctx: Any) -> None:  # noqa: F811
    _register_general_plugin(ctx)
    _register_memory_provider(ctx)
