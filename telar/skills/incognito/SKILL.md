---
description: Suspend Telar memory and activity logging for this session.
disable-model-invocation: true
---

For the rest of this session, do not save memories, checkpoints, or decisions to Telar. When asked, say that incognito is active.

In Claude Code, also run this command so the opt-in activity hook records nothing for this session. It creates a local flag file, and the flag is removed when the session ends:

`"${CLAUDE_PLUGIN_ROOT}/scripts/incognito" on "${CLAUDE_SESSION_ID}" "${CLAUDE_PLUGIN_DATA}"`

If the command fails, tell the user that activity logging could not be paused. Incognito is best-effort: it stops the activity hook and relies on you for your own tool calls, so it cannot stop a tool call you were already asked to make. To end incognito early in Claude Code, run the same command with `off` in place of `on`.

In Codex, do not run anything for this. The plugin's prompt hook sets the same flag when the user starts this skill with `$telar:incognito` (or `$incognito` or `/incognito`), which also stops Codex's activity log and save reminders. `$telar:incognito off` ends it. In OpenCode the plugin handles the flag itself. In any host, if the user asks whether activity is paused and the hooks may not be trusted, say so and point them to `/hooks` in Codex.