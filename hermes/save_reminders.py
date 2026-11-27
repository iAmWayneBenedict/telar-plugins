"""AP21 save reminders for Hermes. Opt-in (`save_reminders`, `TELAR_SAVE_REMINDERS=true`).

After 40 tool calls, or 12 user turns, since the last successful Telar checkpoint or memory save, the next turn gets one
short reminder asking the agent to save anything durable. Counters live in memory and nothing is sent or read from Telar,
so the reminder works while the server is down. Silent when the session is incognito (the outbox's marker) or the
repository has memory turned off.

Hermes has no per-tool context hook, so a reminder that comes due mid-turn is delivered by the next `pre_llm_call`
(the next user turn). `post_tool_call` only counts, which keeps tool calls fast."""

from __future__ import annotations

import json
import logging
import threading
from dataclasses import dataclass
from typing import Any, Callable, Optional

logger = logging.getLogger(__name__)

TOOL_LIMIT = 40
TURN_LIMIT = 12
MAX_SESSIONS = 256
SAVE_TOOLS = frozenset([*(f"mcp__telar__{name}" for name in ("save_memory", "save_memories", "save_checkpoint", "finish_checkpoint", "save_decision")), "telar_remember"])
# telar_remember reports one result per fact; a fact that was rejected is not a save.
SAVED_STATUSES = frozenset({"saved", "updated", "queued"})
# The same wording as the Claude Code, Codex, and OpenCode reminders.
REMINDER = "Telar save check: this session has gone a while without a saved checkpoint or memory. If the work so far produced something durable (a decision, a finished step, or a fact a later session will need), save it now with save_checkpoint or save_memory. If nothing is worth keeping, skip it. Never save transcripts, secrets, or routine progress."


def _saved(tool_name: str, status: str, result: Any) -> bool:
    """A successful Telar save: the call did not error and, for telar_remember, at least one fact was saved or queued."""
    if status == "error":
        return False
    if tool_name != "telar_remember":
        return True
    try:
        payload = json.loads(result) if isinstance(result, str) else result
    except ValueError:
        return False
    items = payload.get("results") if isinstance(payload, dict) else None
    return isinstance(items, list) and any(isinstance(item, dict) and item.get("status") in SAVED_STATUSES for item in items)


@dataclass
class _State:
    tools: int = 0
    turns: int = 0
    armed: bool = False  # this save cycle's reminder has been decided, or is being decided
    checking: bool = False  # due, and the silence check has not run yet
    pending: bool = False  # deliver on the next turn
    generation: int = 0  # bumped by a save, so a check that raced with one is dropped


class SaveReminders:
    def __init__(self, load_enabled: Callable[[], bool], silenced: Callable[[str], bool]) -> None:
        self._load_enabled = load_enabled
        self._silenced = silenced  # (session id) -> True when this session or repository must stay silent
        self._enabled: Optional[bool] = None  # read on every turn, and once before the first tool call
        self._lock = threading.Lock()
        self._states: dict[str, _State] = {}

    def _read_enabled(self) -> bool:
        try:
            return bool(self._load_enabled())
        except Exception:
            return False

    def _state(self, key: str) -> _State:
        state = self._states.get(key)
        if state is None:
            if len(self._states) >= MAX_SESSIONS:
                self._states.pop(next(iter(self._states)))
            state = self._states[key] = _State()
        return state

    @staticmethod
    def _arm_if_due(state: _State) -> None:
        if not state.armed and (state.tools >= TOOL_LIMIT or state.turns >= TURN_LIMIT):
            state.armed = True
            state.checking = True

    def before_turn(self, session_id: str = "", **kwargs: Any) -> Optional[str]:
        """`pre_llm_call`: counts the user turn and returns the reminder when one is due. Never raises."""
        enabled = self._read_enabled()
        with self._lock:
            self._enabled = enabled
            if not enabled:
                return None
            key = session_id or "-"
            state = self._state(key)
            state.turns += 1
            self._arm_if_due(state)
            checking, generation = state.checking, state.generation
        if checking:
            # The lookup reads a project file and possibly git, so it runs outside the lock. A save that lands meanwhile drops it.
            try:
                muted = bool(self._silenced(key))
            except Exception:
                muted = True
            with self._lock:
                if state.generation == generation:
                    state.pending = not muted
                    state.checking = False
        with self._lock:
            if state.pending:
                state.pending = False
                return REMINDER
        return None

    def after_tool(self, tool_name: str = "", session_id: str = "", status: str = "", result: Any = None, **kwargs: Any) -> None:
        """`post_tool_call`: counts a tool call, or resets the cycle after a successful Telar save. A failed or rejected
        save still counts as a tool call, as before. Never raises."""
        try:
            if self._enabled is None:  # a tool call before any turn: read the setting once
                self._enabled = self._read_enabled()
            with self._lock:
                if not self._enabled:
                    return
                state = self._state(session_id or "-")
                if tool_name in SAVE_TOOLS and _saved(tool_name, status, result):
                    state.tools = state.turns = 0
                    state.armed = state.checking = state.pending = False
                    state.generation += 1
                    return
                state.tools += 1
                self._arm_if_due(state)
        except Exception:
            logger.debug("telar save reminder count failed", exc_info=True)
