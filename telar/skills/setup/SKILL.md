---
description: Walk through connecting Telar, linking this repository and choosing the opt-in features, changing nothing until you confirm.
disable-model-invocation: true
---

Walk the user through setup one step at a time. Change nothing until they confirm each change. Never ask for a token in the chat, never print one, and never repeat a server URL or local path back into Telar.

1. Check the current state first. Run the checks from the doctor skill (`/telar:doctor` in Claude Code): its shared script for this host, then `get_telar_status`. Tell the user what is already set and what is missing or unknown.

2. Connection. If the URL or token is missing, or unknown, explain where to set it. In Claude Code, run `/plugin configure telar@telar`; the token is stored as a secret there. In Codex, set `TELAR_URL` and `TELAR_MCP_TOKEN` in the environment that starts Codex. In OpenCode, set the same two variables in the environment that starts OpenCode, or set `url` and `token` in the Telar plugin options with `"token": "{env:TELAR_MCP_TOKEN}"`, never a literal token. The MCP tools sign in through the browser and need no token, so say that a token is needed only for the optional features in step 4.

3. Linked folder. If the repository has no folder, follow the steps of the `/telar:link` command: find the folder, confirm the choice with the user, and ask where the link should live. Write `.telar/project.json` or the private mapping only after that choice. If the repository already has a link, leave it alone unless the user asks to change it.

4. Opt-in features. Each one is off by default, and each sends only what it states:
- Session brief (Claude Code option "Session brief", Codex `TELAR_SESSION_BRIEF=true`): a short, read-only project brief at session start. It needs the token and a link.
- Activity log (Claude Code option "Activity log", Codex `TELAR_ACTIVITY_LOG=true`): after a session with at least 3 tool calls, shares only counts, the branch, a short commit and up to 10 changed file paths. It never sends prompts, replies or file contents, and it needs `notes:write` or `memory:write`.
- Save reminders (Claude Code option "Save reminders", Codex `TELAR_SAVE_REMINDERS=true`): after 40 tool calls, or 12 prompts outside Codex, one local reminder to save anything durable. Nothing is sent to Telar.
- OpenCode (plugin options in `opencode.json`, no hooks): `sessionBrief` and `saveReminders`, each `true` to turn it on. Reminders need no token and the brief needs one. OpenCode has no activity log.
Ask which the user wants. You cannot change Claude Code's plugin options, Codex's environment, or OpenCode's `opencode.json` from here: in Claude Code the user runs `/plugin configure telar@telar`; in Codex they set the variables before starting Codex and trust the hooks in `/hooks`; in OpenCode they edit the Telar plugin options and restart OpenCode. Say that a change applies to sessions that start after it.

5. Memory for this repository. If the user wants memory off here, offer to add `"memory": "off"` to `.telar/project.json`, keeping every other key. Write it only after they confirm.

Finish by suggesting the doctor check in a new session to confirm the result: `/telar:doctor` in Claude Code, and the doctor skill in Codex or OpenCode. Report each change you made, and each one the user made in their settings.