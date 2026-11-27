# Telar plugin for Claude Code and Codex

Connects Claude Code and Codex to a Telar workspace: note, folder, task, memory and finance tools over MCP, and topic
skills that teach the agent how to use them. The skills are `telar-workspace`, `telar-memory`, `telar-tasks`,
`telar-work` and `telar-finance`. `/telar:help` opens the guide. `/telar:setup` connects the plugin and sets the opt-in
features, changing nothing until you confirm each change. `/telar:doctor` checks the link, hooks and token scopes without
changing anything, and says why a session brief is empty.

Before you install, turn on browser sign-in on the Telar server (`TELAR_OAUTH_ENABLED=true`). In Telar, open
**Settings → MCP** and choose **Connect an app**. The MCP server needs no token.

## Claude Code

```sh
claude plugin marketplace add iAmWayneBenedict/telar-plugins
claude plugin install telar@telar --config telar_url=https://YOUR-TELAR-HOST
```

Enter the Telar URL without a trailing slash. Run `/plugin configure telar@telar` to change it or to set the optional
`telar_token`.

## Codex

```sh
codex plugin marketplace add iAmWayneBenedict/telar-plugins
codex plugin add telar@telar
# In Telar, choose Connect an app first: adding the server starts sign-in.
codex mcp add telar --url 'https://YOUR-TELAR-HOST/mcp/'
# Only if sign-in did not finish (choose Connect an app again):
codex mcp login telar
```

Codex has no plugin command component, so help is the `help` skill. The plugin also ships Codex hooks for the optional
features below. Codex runs them only after you trust them: open `/hooks` in the Codex CLI, or choose **Review hooks** in
the desktop app. Codex asks again when a hook script changes.

## Optional token features (Claude Code and Codex)

The MCP tools sign in through the browser and do not need a token. `telar_token` is an agent token from Telar
**Settings → MCP**, and only the features below use it. Copy it when it is created. Start with `notes:read` and the
`coding` tool profile, and add `notes:write` or finance scopes only when needed. In Codex, set `TELAR_MCP_TOKEN` and
`TELAR_URL` (the Telar URL without a trailing slash) in the environment that starts Codex.

The session brief is off by default. Enable `session_brief` (Codex: `TELAR_SESSION_BRIEF=true`) to load a short, read-only
project brief when a session starts. Run `/telar:link` to select a folder and save its ID in `.telar/project.json`, or keep it privately on this machine in `${XDG_CONFIG_HOME:-~/.config}/telar/projects.json`, which maps directories to folder IDs. A folder ID in `.telar/project.json` takes precedence over that mapping. Without a link,
Telar can match an existing `Projects/<repository>` folder. The hook sends only the folder ID or repository slug, and
prints nothing when the repository isn't linked or Telar is unavailable. Use an `https://` URL, because the token
travels in a request header.

## Activity log (opt-in, Claude Code and Codex)

Enable `activity_log` in the plugin configuration (Codex: `TELAR_ACTIVITY_LOG=true`) to let other agents see what happened on a project. It is off by default and needs a token with `memory:write` or `notes:write`, plus `python3` and `curl`. After a turn in a session with at least 3 tool calls, the `Stop` hook sends Telar one entry for the session (later turns replace it): the project (folder ID or repository slug), the branch, a short commit hash, up to 10 changed repository-relative paths from `git status`, the tool-call and prompt counts, and a hashed session key. Prompts, replies, transcripts, diffs, and file contents never leave your machine. Claude Code reads the counts from its local transcript; Codex counts them in its hooks. Telar keeps the latest 30 entries per project in `AI Memories/Workstreams/<project>/Activity.md`, and other agents' session briefs show the latest 5 from agents other than themselves.

The hook sends nothing, and prints nothing, when the option is off, the token or URL is missing, the repository has `"memory": "off"` in `.telar/project.json`, the session is incognito, fewer than 3 tool calls happened, or Telar is unavailable (2-second timeout). A paused agent token or a project with memory turned off in Telar is refused by the server. The hook uses `Stop` rather than `SessionEnd` because Claude Code gives `SessionEnd` hooks a 1.5-second budget that plugins cannot raise; `SessionEnd` only clears local flags. The Codex hook also reports on `Stop`, but Codex runs it in the background and cancels unfinished background hooks when a session ends, so the report for a session's final turn can be lost. Codex gives a subagent's hooks the parent session ID, so a subagent's tool calls count toward its parent.

## Save reminders (opt-in, Claude Code and Codex)

Enable `save_reminders` in the plugin configuration (Codex: `TELAR_SAVE_REMINDERS=true`) to remind the agent to save at the right moments, instead of after every turn. It is off by default. It needs no token, no network, and no reachable Telar server. The reminder is local: nothing is sent to Telar, and no transcript is read into storage.

The `UserPromptSubmit` and `PostToolUse` hooks count prompts and tool calls per session in the plugin data directory. After 40 tool calls, or 12 prompts in Claude Code, since the last successful `save_checkpoint`, `finish_checkpoint`, `save_memory`, `save_memories`, or `save_decision`, the hook adds one short reminder to the model's context. The reminder asks the agent to save a checkpoint or a durable fact if that is worthwhile, and to skip it if not. Each save cycle gets one reminder; a successful save resets both counters and re-arms the reminder. Codex counts tool calls only. Codex has no failed-tool event either, so a save counts as successful unless its response reports an error.

The hook stays silent in incognito sessions, in repositories with `"memory": "off"`, and in delegated T3 child threads. Counting is plain shell, so tool calls pay little for it. The project lookup runs only when a reminder is due. A session's counter file is removed when a Claude Code session ends, and files older than 30 days are swept. Codex's reminder is `additionalContext` from a synchronous `PostToolUse` hook. Codex runs an async hook in the background and delivers its output later, so the reminder stays synchronous and arrives with the turn that caused it. A Telar save call, and a call a subagent makes (its hook input carries an `agent_id`), neither counts nor consumes the reminder.

## Session privacy

Use `/telar:incognito` to suspend memory, checkpoint, and decision saves for the rest of the session. In Claude Code it also creates a flag file keyed by the session ID in the plugin data directory (`${CLAUDE_PLUGIN_DATA}`, or a per-user directory under the system temporary directory when Claude Code does not provide one), and the activity hook records nothing while the flag exists. The flag is removed when the session ends; run the command with `off` to end incognito early. Incognito is best-effort: the flag stops the activity hook, but the instruction not to save relies on the agent. Set `"memory": "off"` in `.telar/project.json` to omit memory from the session brief, stop activity reports, and tell agents not to save memory for that repository. Codex has no incognito command, so its prompt hook sets the same flag when a prompt starts with `$telar:incognito`, `$incognito`, or `/incognito` (a Markdown-link form such as `[$telar:incognito](path)` also counts). Text after the name on the same line is the argument: `off` ends incognito, and anything else keeps it on. A mention in the middle of a prompt does nothing. The hook matches the prompt in memory and stores none of its text. It works even when activity logging and save reminders are off, and it runs before the model's first tool call. Codex has no session-end hook, so its flag is swept after 30 days without a prompt. The Codex hooks honor the same `"memory": "off"` setting.

## Hand-off

`/telar:handoff <agent>` saves a workstream checkpoint, then creates a task assigned to that agent label (for example `codex`) that links the checkpoint. It needs a token with task write access (`notes:write`) as well as checkpoint access; without it the checkpoint is still saved and the agent tells you to create the task yourself. The target agent sees the task first in its session brief for the same project.

## T3 Code

T3 Code runs Claude Code and Codex as providers, so the two plugins above are the T3 install; there is no separate T3 plugin. Settings → MCP lists a "T3 Code" entry with the same install steps.

- **Thread key.** The activity hook detects T3 when `CLAUDE_CODE_ENTRYPOINT` is `t3-code` and `T3CODE_THREAD_ID` is a UUID. It then sends the raw T3 thread ID (it is not secret) as the thread key. In any other case it sends `sha256("<host>:<session id>")`; a malformed T3 ID is never sent. Codex hooks always send the hashed key (`sha256("codex:<session id>")`), because Codex has no verified T3 environment variable.
- **Worktrees.** The project slug comes from the git common directory (after `TELAR_PROJECT` and the origin name), so every worktree of one repository, including T3 worktrees, resolves to the same project.
- **Hand-off launch.** Only inside T3 with an executable at `$T3CODE_CLI_PATH`, `/telar:handoff` offers to run `t3 thread start` in the same project with the checkpoint link as the first message. It runs only after you confirm, and outside T3 it never offers.
- **Delegated children.** Inside T3, `scripts/t3-thread` runs `t3 thread show --json` for the current thread. When `relationshipToParent` is `subagent`, the activity hook sends nothing and the outbox hook queues no checkpoint, because the parent thread owns the workstream. Memory and decision saves are not affected, and a checkpoint tool the agent calls directly is not blocked. A missing CLI, an error, a 1-second timeout, or any other value means "not a child". The answer is cached per thread in the plugin data directory (a failed lookup for 10 minutes). `CLAUDE_CODE_CHILD_SESSION` is not used: top-level T3 sessions set it too. Checked on 2026-11-27 with one delegated child and its top-level parent; forked and handed-off threads were not observed. Delegated T3 Codex threads are not detected: the Codex hooks have no verified T3 environment or child-thread signal, so a delegated Codex thread counts and reports as a top-level session.
- **Open in T3.** The same lookup reads the environment ID from the thread's `link`. The activity hook sends only that ID; Telar builds `https://app.t3.codes/threads/<environment id>/<thread id>` itself and adds it to the entry in `Activity.md` and to the session brief. Entries with hashed keys, and checkpoints (which store no thread key), have no link.
