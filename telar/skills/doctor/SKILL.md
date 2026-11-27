---
description: Check the Telar connection, linked folder, hooks and token scopes, and say why a session brief is empty.
disable-model-invocation: true
---

Diagnose the Telar setup without changing anything. Answer in short lines. Never print a token, a server URL, or a local path, and never save this report to Telar.

1. Run the shared read-only script for this host, and show its output. It reports the linked folder and where it came from, the hook switches, and whether the URL and token are present. Claude Code: `"${CLAUDE_PLUGIN_ROOT}/scripts/doctor" claude`. Codex: `../../scripts/doctor codex`, run from this skill's own directory, because the plugin root is two directories up from it. A value the script marks unknown is unknown: Claude Code does not show plugin settings to a script, so say so and do not guess. If the script does not exist, the plugin scripts are not available in this client: skip it and find the folder by hand. OpenCode has no script. Read the Telar entry in `opencode.json` and report only which options it sets (`url`, `token`, `sessionBrief`, `saveReminders`), never a token value. Check `TELAR_URL` and `TELAR_MCP_TOKEN` only as set or not set. The linked folder ID is the `folder_id` in `.telar/project.json` at the repository root. When that file has no `folder_id`, read the private mapping at `${XDG_CONFIG_HOME:-$HOME/.config}/telar/projects.json`: use the folder ID of the longest key in its `paths` object that is the working directory or one of its parents, comparing resolved real paths. A missing or malformed mapping counts as no entry. Pass only the folder ID, never a directory path. Then say whether the repository is linked, and if so how.

2. Call `get_telar_status`, which changes nothing. Report whether the server answered, and the error code if it did not. If it answered, report the server and integration versions, the token's scopes, and its expiry. Warn when the integration versions differ or the token expires within 14 days.

3. If the user asks why the session brief is empty, or the brief was empty, explain the first cause below that applies. Check them in this order:
- The brief is off: the script shows `session brief: off`, or `unknown`, or in OpenCode `sessionBrief` is not `true`. In Claude Code, turn on the "Session brief" option with `/plugin configure telar@telar`. In Codex, set `TELAR_SESSION_BRIEF=true` before starting Codex. In OpenCode, set `sessionBrief: true` in the Telar plugin options in `opencode.json` and restart OpenCode.
- No link: the repository has no folder ID, and no Telar project folder matches its name, so the server answers with no content (204) and the brief is empty. Run `/telar:link`.
- Token rejected: `get_telar_status` failed as unauthorized. The server answers 401. Create a new agent token in Telar Settings → MCP and update the plugin setting or `TELAR_MCP_TOKEN`.
- Missing `notes:read`: the token answers but its scopes do not include `notes:read`. The server answers 403. Add that scope in Telar Settings → MCP.
- Folder not found: the linked folder ID no longer exists. The server answers 404. Confirm with `find_folder` and the `folder_id`, then run `/telar:link` again if it is gone.
- Unreachable: `get_telar_status` could not reach the server. The hook gives up after 2 seconds and prints nothing. Check the URL and that Telar is running.
- Memory off here: `"memory": "off"` is in `.telar/project.json`. The brief then keeps only its header and open tasks, dropping Core memory, decisions, active workstreams and activity.
- Otherwise the hook did not run at a session start. Say that the brief only appears at session start, and only with the option on.

4. Hooks: state which are on, which are off, and which are unknown, using the script's output. Each opt-in hook is off by default. The offline outbox and the pre-compaction flush are always installed, and they send only when a URL and token are set. OpenCode has no hooks: state its `sessionBrief` and `saveReminders` options from `opencode.json` (reminders need no token), and say that activity logging is not available there.

Change nothing in this command. If a setting needs changing, say which one and offer the steps from `/telar:setup`.