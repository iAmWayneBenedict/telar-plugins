# Telar plugin for Claude Code and Codex

Connects Claude Code and Codex to a Telar workspace: note, folder, task, memory and finance tools over MCP, and topic
skills that teach the agent how to use them. The skills are `telar-workspace`, `telar-memory`, `telar-tasks`,
`telar-work` and `telar-finance`. `/telar:help` opens the guide.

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

Codex has no plugin command component, so help is the `help` skill. Codex hooks are documented only for Codex
desktop, so this plugin installs no Codex session hook.

## Optional token features (Claude Code)

The MCP tools sign in through the browser and do not need a token. `telar_token` is an agent token from Telar
**Settings → MCP**, and only the features below use it. Copy it when it is created. Start with `notes:read` and the
`coding` tool profile, and add `notes:write` or finance scopes only when needed.

The session brief is off by default. Enable `session_brief` to load a short, read-only project brief when a Claude
Code session starts. Run `/telar:link` to select a folder and save its ID in `.telar/project.json`. Without a link,
Telar can match an existing `Projects/<repository>` folder. The hook sends only the folder ID or repository slug, and
prints nothing when the repository isn't linked or Telar is unavailable. Use an `https://` URL, because the token
travels in a request header.

## Activity log (opt-in, Claude Code only)

Enable `activity_log` in the plugin configuration to let other agents see what happened on a project. It is off by default and needs a token with `memory:write` or `notes:write`, plus `python3` and `curl`. After a turn in a session with at least 3 tool calls, the `Stop` hook sends Telar one entry for the session (later turns replace it): the project (folder ID or repository slug), the branch, a short commit hash, up to 10 changed repository-relative paths from `git status`, the tool-call and prompt counts, and a hashed session key. Prompts, replies, transcripts, diffs, and file contents never leave your machine; the counts are read from the local transcript. Telar keeps the latest 30 entries per project in `AI Memories/Workstreams/<project>/Activity.md`, and other agents' session briefs show the latest 5 from agents other than themselves.

The hook sends nothing, and prints nothing, when the option is off, the token or URL is missing, the repository has `"memory": "off"` in `.telar/project.json`, the session is incognito, fewer than 3 tool calls happened, or Telar is unavailable (2-second timeout). A paused agent token or a project with memory turned off in Telar is refused by the server. The hook uses `Stop` rather than `SessionEnd` because Claude Code gives `SessionEnd` hooks a 1.5-second budget that plugins cannot raise; `SessionEnd` only clears local flags.

## Session privacy

Use `/telar:incognito` to suspend memory, checkpoint, and decision saves for the rest of the session. In Claude Code it also creates a flag file keyed by the session ID in the plugin data directory (`${CLAUDE_PLUGIN_DATA}`, or a per-user directory under the system temporary directory when Claude Code does not provide one), and the activity hook records nothing while the flag exists. The flag is removed when the session ends; run the command with `off` to end incognito early. Incognito is best-effort: the flag stops the activity hook, but the instruction not to save relies on the agent. Set `"memory": "off"` in `.telar/project.json` to omit memory from the session brief, stop activity reports, and tell agents not to save memory for that repository.

## Hand-off

`/telar:handoff <agent>` saves a workstream checkpoint, then creates a task assigned to that agent label (for example `codex`) that links the checkpoint. It needs a token with task write access (`notes:write`) as well as checkpoint access; without it the checkpoint is still saved and the agent tells you to create the task yourself. The target agent sees the task first in its session brief for the same project.

## T3 Code

T3 Code runs Claude Code and Codex as providers, so the two plugins above are the T3 install; there is no separate T3 plugin. Settings → MCP lists a "T3 Code" entry with the same install steps.

- **Thread key.** The activity hook detects T3 when `CLAUDE_CODE_ENTRYPOINT` is `t3-code` and `T3CODE_THREAD_ID` is a UUID. It then sends the raw T3 thread ID (it is not secret) as the thread key. In any other case it sends `sha256("<host>:<session id>")`; a malformed T3 ID is never sent. Codex has no hook and no verified environment variable, so it is not detected.
- **Worktrees.** The project slug comes from the git common directory (after `TELAR_PROJECT` and the origin name), so every worktree of one repository, including T3 worktrees, resolves to the same project.
- **Hand-off launch.** Only inside T3 with an executable at `$T3CODE_CLI_PATH`, `/telar:handoff` offers to run `t3 thread start` in the same project with the checkpoint link as the first message. It runs only after you confirm, and outside T3 it never offers.
- **Delegated children.** Inside T3, `scripts/t3-thread` runs `t3 thread show --json` for the current thread. When `relationshipToParent` is `subagent`, the activity hook sends nothing and the outbox hook queues no checkpoint, because the parent thread owns the workstream. Memory and decision saves are not affected, and a checkpoint tool the agent calls directly is not blocked. A missing CLI, an error, a 1-second timeout, or any other value means "not a child". The answer is cached per thread in the plugin data directory (a failed lookup for 10 minutes). `CLAUDE_CODE_CHILD_SESSION` is not used: top-level T3 sessions set it too. Checked on 2026-11-27 with one delegated child and its top-level parent; forked and handed-off threads were not observed.
- **Open in T3.** The same lookup reads the environment ID from the thread's `link`. The activity hook sends only that ID; Telar builds `https://app.t3.codes/threads/<environment id>/<thread id>` itself and adds it to the entry in `Activity.md` and to the session brief. Entries with hashed keys, and checkpoints (which store no thread key), have no link.
