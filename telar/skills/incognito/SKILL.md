---
description: Suspend Telar memory and activity logging for this session.
disable-model-invocation: true
---

For the rest of this session, do not save memories, checkpoints, or decisions to Telar. When asked, say that incognito is active.

In Claude Code, also run this command so the opt-in activity hook records nothing for this session. It creates a local flag file, and the flag is removed when the session ends:

`"${CLAUDE_PLUGIN_ROOT}/scripts/incognito" on "${CLAUDE_SESSION_ID}" "${CLAUDE_PLUGIN_DATA}"`

If the command fails, tell the user that activity logging could not be paused. Incognito is best-effort: it stops the activity hook and relies on you for your own tool calls, so it cannot stop a tool call you were already asked to make. Codex has no activity hook, so only the instruction above applies there. To end incognito early, run the same command with `off` in place of `on`.