# Telar plugins

Connect Claude Code, Codex and Hermes Agent to a Telar workspace. The plugins give your agent Telar's note, folder,
task, memory and finance tools over MCP, plus skills that explain how to use them.

This repository is generated from Telar's source. Changes made here are replaced by the next export.

## Before you install

1. Turn on browser sign-in on your Telar server. Set `TELAR_OAUTH_ENABLED=true` in the server's environment, restart it,
   and serve it over `https://`.
2. In Telar, open **Settings → MCP** and choose **Connect an app**. You have 10 minutes, and only one app can connect at a
   time. Then approve the sign-in when your agent asks for it. Choose it again for each app you connect.

The MCP tools need no token. An agent token is optional and only turns on the Claude Code features listed under
[Optional token features](#optional-token-features).

## Claude Code

```sh
claude plugin marketplace add iAmWayneBenedict/telar-plugins
claude plugin install telar@telar --config telar_url=https://YOUR-TELAR-HOST
```

You can also install first and set the URL afterwards with `claude plugin configure telar@telar`, or with
`/plugin configure telar@telar` inside Claude Code. Enter the Telar URL without a trailing slash.

When the Telar server asks for sign-in, Claude Code opens it in your browser. `/mcp` shows the server's state.

## Codex

```sh
codex plugin marketplace add iAmWayneBenedict/telar-plugins
codex plugin add telar@telar
# In Telar, choose Connect an app first: adding the server starts sign-in.
codex mcp add telar --url 'https://YOUR-TELAR-HOST/mcp/'
# Only if sign-in did not finish (choose Connect an app again):
codex mcp login telar
```

The plugin supplies the skills. You add the MCP server yourself because it needs your Telar address. This plugin
installs no session hooks for Codex, so the optional features below are Claude Code only.

## Hermes Agent

```sh
hermes plugins install iAmWayneBenedict/telar-plugins/hermes --enable
hermes mcp add telar --url 'https://YOUR-TELAR-HOST/mcp/' --auth oauth
hermes mcp login telar
```

`--enable` also makes Telar the memory provider (`memory.provider: telar`). The memory provider, note recall and nightly
cleanup need an agent token in the Hermes profile's `.env`, as described in the [Hermes plugin README](hermes/README.md).
Without that token the memory provider reports itself unavailable. The MCP tools still work with browser sign-in.

## Optional token features

Claude Code uses an agent token only for these features, and only when you set it:

| Feature | Setting | Token needs |
| --- | --- | --- |
| Session brief | `session_brief` (off by default) | `telar_token` |
| Activity log | `activity_log` (off by default) | `memory:write` or `notes:write` |
| Offline outbox | always on; sends nothing without a token | `telar_token` |

Create the token in Telar **Settings → MCP** and copy it when it is shown. Use an `https://` URL, because the token
travels in a request header. Enter the token with `/plugin configure telar@telar` so Claude Code stores it as a secret.

## What is in this repository

- `.claude-plugin/marketplace.json` and `.agents/plugins/marketplace.json`: the marketplace catalogs for Claude Code and Codex.
- `telar/`: the Claude Code and Codex plugin (skills, hooks and helper scripts).
- `hermes/`: the Hermes Agent plugin.
