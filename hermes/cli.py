"""`hermes telar status` and `hermes telar link`. Neither prints the token."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any, Callable, Optional

from . import project
from .client import TelarClient, TelarError, Transport
from .settings import Settings, load_settings
from .version import INTEGRATION_VERSION

EXPIRY_WARNING_DAYS = 14
BROWSER_SIGN_IN = (
    "Browser sign-in (mcp_servers.telar.auth: oauth, then `hermes mcp login telar`) covers Hermes' MCP tools only; "
    "this command, the memory provider, note recall, the outbox and nightly cleanup need TELAR_MCP_TOKEN."
)


def setup_argparse(subparser: argparse.ArgumentParser) -> None:
    commands = subparser.add_subparsers(dest="telar_command")
    commands.add_parser("status", help="Show the Telar connection, versions, scopes, and token expiry")
    link = commands.add_parser("link", help="Link this repository to a Telar project folder")
    link.add_argument("--folder-id", help="Use this Telar folder ID instead of searching by project name")
    link.add_argument("--dir", default=".", help="Repository directory (default: current directory)")


def _client(settings: Settings, transport: Optional[Transport]) -> TelarClient:
    return TelarClient(settings.url, settings.token, transport)


def _fail(message: str) -> "SystemExit":
    print(message)
    return SystemExit(1)


def status(settings: Settings, transport: Optional[Transport] = None) -> None:
    if not settings.configured:
        raise _fail("Telar is not configured. Set TELAR_MCP_TOKEN in the Hermes profile .env and the URL in mcp_servers.telar.url. " + BROWSER_SIGN_IN)
    try:
        data = _client(settings, transport).call("get_telar_status", timeout=5.0)
    except TelarError as error:
        raise _fail(f"Telar is unreachable or rejected the token ({error.code}).")
    caps = data.get("capabilities") or {}
    days = data.get("days_until_expiry")
    print(f"Telar server {data.get('server_version', 'unknown')}, integration {data.get('integration_version', 'unknown')} (plugin {INTEGRATION_VERSION})")
    if str(data.get("integration_version", "")).split(".")[0] != INTEGRATION_VERSION.split(".")[0]:
        print("WARNING: the plugin and server integration versions do not match; update the plugin or the server.")
    print(f"Agent: {data.get('agent') or 'unknown'}   Tool profile: {data.get('tool_profile') or 'unknown'}")
    print(f"Scopes: {', '.join(data.get('scopes') or []) or 'none'}")
    print("Capabilities: " + (", ".join(sorted(key for key, on in caps.items() if on and key != "read_only")) or "none") + ("  (server is read-only)" if caps.get("read_only") else ""))
    if data.get("expires_at") is None:
        print("Token expiry: none")
    else:
        print(f"Token expires in {days} day(s)" if isinstance(days, int) else f"Token expires at {data['expires_at']}")
        if isinstance(days, int) and days <= EXPIRY_WARNING_DAYS:
            print(f"WARNING: this token expires within {EXPIRY_WARNING_DAYS} days. Rotate it in Telar Settings, then update TELAR_MCP_TOKEN.")


def link(settings: Settings, directory: str = ".", folder_id: Optional[str] = None, transport: Optional[Transport] = None, environ: Optional[dict] = None) -> None:
    if not settings.configured:
        raise _fail("Telar is not configured. Set TELAR_MCP_TOKEN and the URL first. " + BROWSER_SIGN_IN)
    client = _client(settings, transport)
    root = project.repository_root(str(Path(directory).resolve()))
    try:
        if folder_id:
            found = client.call("find_folder", {"folder_id": folder_id}, timeout=5.0)
            chosen = found.get("id")
        else:
            slug = project.derive_slug(root, environ)
            if not slug:
                raise _fail("Could not derive a usable project name. Set TELAR_PROJECT or pass --folder-id.")
            matches = client.call("find_folder", {"path": slug}, timeout=5.0).get("items") or []
            if len(matches) != 1:
                lines = [f"  {item.get('id')}  {item.get('name')}" for item in matches[:10]]
                raise _fail((f"No Telar folder named '{slug}' was found." if not matches else f"{len(matches)} Telar folders are named '{slug}'; pick one with --folder-id:\n" + "\n".join(lines)))
            chosen = matches[0].get("id")
    except TelarError as error:
        raise _fail(f"Could not look up the Telar folder ({error.code}).")
    if not project.folder_id({"folder_id": chosen}):
        raise _fail("Telar did not return a usable folder ID.")
    target = Path(root) / ".telar" / "project.json"
    existing = project.read_link(root)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({**existing, "folder_id": chosen}, indent=2) + "\n", encoding="utf-8")
    print(f"Linked this repository to Telar folder {chosen} ({target}).")


def handle(args: Any, settings: Optional[Settings] = None, transport: Optional[Transport] = None) -> None:
    settings = settings or load_settings()
    command = getattr(args, "telar_command", None)
    if command == "status":
        status(settings, transport)
    elif command == "link":
        link(settings, getattr(args, "dir", "."), getattr(args, "folder_id", None), transport)
    else:
        print("Usage: hermes telar <status|link>")


# Public export: the memory loader reads these names from cli.py.
def register_cli(subparser: argparse.ArgumentParser) -> None:
    setup_argparse(subparser)


def telar_command(args: Any) -> None:
    handle(args, load_settings())
