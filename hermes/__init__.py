"""Telar plugin for Hermes Agent.

`register(ctx)` runs in two loaders. The general plugin loader (after `hermes plugins enable telar`) adds the opt-in
note-recall hook, the offline outbox hooks (see `outbox.py`) and the nightly memory cleanup (see `consolidation.py`).
The memory provider loader (`memory.provider: telar`) captures the provider (see `memory.py`). `hermes telar` comes
from `cli.py`."""

from __future__ import annotations

from typing import Any

from . import consolidation
from .cli import handle, setup_argparse
from .memory import origin_for_platform
from .note_recall import NoteRecallHook
from .outbox import OutboxHooks
from .settings import load_settings
from .version import INTEGRATION_VERSION

__version__ = INTEGRATION_VERSION
_OPTIONS = ("url", "auto_save", "note_recall", "skip_platforms", "recall_timeout")


def register(ctx: Any) -> None:
    def overrides() -> dict:
        get = getattr(ctx, "get_config", None)
        return {key: value for key in _OPTIONS if get and (value := get(key)) is not None}

    consolidation.register(ctx, lambda: load_settings(overrides=overrides()))
    ctx.register_hook("pre_llm_call", NoteRecallHook(lambda: load_settings(overrides=overrides())))
    outbox = OutboxHooks(lambda: load_settings(overrides=overrides()), origin_for_platform)
    ctx.register_hook("on_session_start", outbox.on_session_start)
    ctx.register_hook("post_tool_call", outbox.post_tool_call)
    ctx.register_cli_command(
        name="telar",
        help="Telar workspace: status and repository link",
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
