# Telar for Hermes Agent

A Hermes plugin that connects Hermes to a Telar workspace:

- **Memory provider `telar`** (`memory.provider: telar`): recalls Telar memories on the first turn or a clear topic
  shift, and saves durable facts to Hermes' own folder (`AI Memories/<token name>/`).
- **Note recall hook** (opt-in): adds up to five matching, linked Telar note snippets to a turn.
- **Nightly memory cleanup** (on by default): merges duplicate memories, archives old ones and turns contradictions
  into a task for you.
- **CLI**: `hermes telar status`, `hermes telar doctor` and `hermes telar link`.

The MCP tools are a separate connection (`mcp_servers.telar`). Install the plugin from this repository; no package
index or local checkout is needed.

## Install

```bash
hermes plugins install iAmWayneBenedict/telar-plugins/hermes --enable
hermes mcp add telar --url 'https://YOUR-TELAR-HOST/mcp/' --auth oauth
hermes mcp login telar
```

`--enable` also selects Telar as the memory provider (`memory.provider: telar`).

Browser sign-in covers the MCP tools. Before `hermes mcp login telar`, set `TELAR_OAUTH_ENABLED=true` on the Telar
server, then in Telar open **Settings → MCP** and choose **Connect an app**. Approve the request in the browser.

The memory provider, note recall, the offline outbox, nightly cleanup and `hermes telar status` need an agent token,
and browser sign-in does not cover them. Create one in Telar **Settings → MCP** with `memory:write` and `notes:read`
(add `notes:write` if Hermes should create and edit notes), then add it to the Hermes profile's `.env`, never to
`config.yaml`:

```bash
echo 'TELAR_MCP_TOKEN=<token from Telar Settings → MCP>' >> ~/.hermes/.env
```

Until the token is set the memory provider reports itself unavailable. `hermes telar status` shows the connection,
the token's scopes and its expiry.

## Options

All optional. Precedence: Hermes plugin settings (`plugins.entries.telar.settings.*`), environment, `$HERMES_HOME/telar.json`.

| Option | Env | Default | Meaning |
| --- | --- | --- | --- |
| `url` | `TELAR_URL` | `mcp_servers.telar.url` | Telar MCP URL |
| `auto_save` | `TELAR_AUTO_SAVE` | `false` | Mirror facts Hermes marks for memory to Telar automatically |
| `note_recall` | `TELAR_NOTE_RECALL` | `false` | Turn on the note-recall hook |
| `save_reminders` | `TELAR_SAVE_REMINDERS` | `false` | Remind the agent once to save after 40 tool calls or 12 turns since its last Telar save (local only; nothing is sent) |
| `skip_platforms` | `TELAR_SKIP_PLATFORMS` | `api_server` | Platforms the note hook skips |
| `recall_timeout` | `TELAR_RECALL_TIMEOUT` | `2` | Seconds before recall gives up (0.1–7, under Hermes' 8-second hook cutoff; the note hook uses at most 2) |

The token is read only from `TELAR_MCP_TOKEN` (Hermes' secret scope or environment). The URL must be `http` or `https`; anything else counts as unset. The client never follows redirects, so the token is not sent to another URL.

## What is stored, and what never is

- **Recall** (`recall_memories`) runs only on the first non-trivial turn of a session or when the topic clearly shifts: at least three content words, fewer than 25% shared with the session's topic so far. The server applies its own gate (two matching terms), an 800-character budget and a relevance threshold, so most turns add nothing. A project with memory turned off in Telar gets nothing. Memories already shown in the session are not repeated. The block is injected exactly as the server returns it, labelled as reference data, not instructions.
- **Saves** are only facts Hermes marks for memory through its built-in memory tool (`on_memory_write`: add or replace), sent in batches of at most 20 through `save_memories`, with the origin mapped from the Hermes platform (`telegram`, `discord`, `cli` for `cli`/`tui`/`local`, `desktop`, `web` for `webhook`, else `unknown`, which the server treats as external). `api_server` and `acp` are shared by other clients, so they are `unknown` too; Telar chat sessions will be tagged `telar-chat` once Hermes carries a reliable source marker for them. They happen only when `auto_save` is on. With it off, a fact is saved only when you ask Hermes to remember it: the `telar_remember` tool, which Hermes is told to use only on request.
- **Never stored:** whole turns, transcripts, tool output, code, credentials. The server rejects credential-looking text (`sensitive_content`) and anything on the forget list (`memory_forgotten`).
- **Project:** the working directory Hermes passes as `cwd` (the process directory if absent) resolves exactly like the Claude Code, Codex and OpenCode integrations: `folder_id` from `<git top-level>/.telar/project.json`, else the folder ID of the longest directory in the private mapping `${XDG_CONFIG_HOME:-~/.config}/telar/projects.json` that contains the working directory, else `TELAR_PROJECT`, the git `origin` name, the parent of the git common directory (worktrees share a project), the top-level folder name, then `workstation` outside git. That project is sent with every recall and save, so the server's per-project switch also covers unlinked repositories. If no Telar folder matches it, the server answers `not_found`; the provider then repeats the call without a project and stops sending it for that session. With `"memory": "off"` there, or a folder name that is not a usable project name (for example one with a space) and no link, the provider does no recall, no saves, and does not offer `telar_remember`.
- **Quiet refusals:** `memory_paused`, `memory_disabled_for_project`, and rejected items are skipped without any message; after a whole-call refusal the plugin stops trying for the session. Pause or turn off memory in Telar (Settings → MCP, or the project's memory switch), or put `"memory": "off"` in `.telar/project.json`.
- **Note recall hook:** read-only. It returns at most five titled, linked snippets, nothing on any error or after the 2-second deadline, and nothing for sessions started by Telar's own chat (platform `api_server`), which already receives page context from Telar.

## Offline outbox

When a save fails and Telar does not answer (no connection, or a server error), it is queued in `$HERMES_HOME/telar-outbox/` and sent in the background when the next session starts. It is the same script as the Claude Code and Codex plugin (`outbox_script.py`, generated): `0600` file, 200 items or 256 KB, 7 days, a local secret scan before anything is written, sent only to the URL it was queued for, and kept until Telar accepts or permanently rejects it. It needs a Unix system.

When Telar is the memory provider, the outbox is also sent before Hermes compacts the context (the provider's `on_pre_compress` hook). The send runs in the background, so compaction never waits for it, and the compaction summary gets nothing from Telar. The hook is part of the memory provider, so it does not run when Telar is only the general plugin.

- **Memory provider:** facts from `telar_remember` (which then reports `queued`) and, with `auto_save` on, facts Hermes marked for memory. Their origin is kept. If Telar has no folder for the queued project, the fact is sent without it, as online saves are.
- **Plugin hooks** (`hermes plugins enable telar`): a `mcp__telar__save_*` or `finish_checkpoint` call that failed in transport, if you added those tools to the allowlist (the generated one has none of them).
- **Opt-outs:** memory off for the project and non-primary agents queue nothing; memory off is rechecked before sending. Hermes has no incognito command.
- **Not captured:** MCP calls while the Telar tools never loaded, approvals you refused, interrupted calls, note and task writes, and activity entries (the plugin logs no activity).

## Nightly memory cleanup

The plugin registers a Hermes idle task (`ctx.register_idle_task("consolidate")`, no cron entry and no setup step). Hermes polls it while idle (the gateway about every hour, also at CLI/TUI startup); it does one pass per night, at the first poll after 02:00 local time. If Hermes was off then, the pass runs at the next poll. Keep the gateway running for a real nightly schedule. Hermes versions without idle tasks skip it.

It needs a token created for the Hermes agent with `memory:write`, and uses the same URL and token as above.

- **Without a model:** exact duplicates merge into `AI Memories/Shared`, a fact two agents saved and Telar has recalled at least 3 times moves to Core (while Core has room), and facts not recalled for 120 days move to `AI Memories/Archive`.
- **With a model:** related pairs of facts are judged "contradiction", "superseded" or "unrelated". Facts are sent as untrusted JSON data, and the reply can only pick a verdict for a numbered pair. A contradiction or a superseded fact becomes a task assigned to you and changes no facts. A judged pair is not asked again until one of its facts changes; a missing or invalid verdict, or a task Telar did not write, is asked again. Before each model call the job asks Telar (`POST /api/agent/consolidation/check`) which of those lines are still current, so a fact you forgot or edited meanwhile is not sent; an older Telar server without this route gets no cleanup. When the nightly budget runs out inside a group, the next night resumes at its first unjudged pair; if a whole night's budget settles nothing, the pairs it asked about are passed over. The task names no fact; the facts are shown on Telar's Memories page. Facts on different pages and topics of one pass are compared by the same rule as facts on one page; the job keeps them in memory only, so after Hermes restarts it reads the pass again from the top without asking about judged pairs again.
- **Which model:** the auxiliary slot `telar_consolidation`. It follows your main model until you set a small one:

  ```yaml
  auxiliary:
    telar_consolidation:
      provider: <provider>
      model: <a small model>
  ```

- **Budget:** the nightly token budget in Telar (Settings → MCP, default 20,000). The job estimates each call before making it, stops when the next one would not fit, and continues the next night. Some providers ignore a call's output limit, so the budget is not a hard cap: one call can overshoot it, and once reported usage reaches the budget no further call is made that night. A pair of facts too large for the whole budget is skipped and counted in the job's run summary.
- **Turn it off:** the switch in Telar (Settings → MCP → Memory cleanup). On one Hermes profile only: `hermes plugins idle-tasks telar --pause consolidate` (listed after its first poll), or `hermes plugins disable telar`.

It stays quiet when cleanup is off, Telar is unconfigured, offline or read-only, or the agent's memory is paused. Its state file (`consolidation.json` in the plugin data directory) holds dates, a token count and digests of line IDs, never memory text. Hermes' own log records each model call's provider, model and token count. Hermes' other log lines are suppressed while the job's own model call runs, because a provider error can quote the facts sent to it.

## Commands

- `hermes telar status` prints the server and plugin versions, scopes, tool profile, capabilities and the token's expiry (with a warning at 14 days or fewer). It never prints the token.
- `hermes telar doctor [--dir PATH]` is read-only. It shows the linked folder and where it came from (`.telar/project.json`, the private mapping, or the repository name), whether memory is off, whether the URL and token are present (never their values), which features are on, and the token's scopes from `get_telar_status`. It writes nothing and sends one status call only when the URL and token are set. A rejected token or an unreachable server is reported without echoing the response.
- `hermes telar link [--folder-id ID] [--dir PATH]` looks up the repository's project folder with `find_folder` (name from `TELAR_PROJECT`, the git origin, the git common directory, or the folder name) and writes `.telar/project.json` containing only the folder ID.
