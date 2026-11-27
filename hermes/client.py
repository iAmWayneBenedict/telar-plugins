"""Minimal Telar MCP client: JSON-RPC `tools/call` over Streamable HTTP with a bearer token.

The Telar gateway is stateless (no session handshake) and answers with JSON or a single SSE event. The
transport is injectable so tests can reach the real gateway in-process. The token is only ever placed in
the Authorization header; it never appears in errors or logs, and redirects are refused so the header is
never replayed to another URL."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from typing import Any, Callable, Optional

from . import _compat
from .version import INTEGRATION_VERSION

Transport = Callable[[str, dict, Optional[bytes], float], "tuple[int, str]"]  # no body means GET


class TelarError(Exception):
    """A Telar failure with a stable code (`memory_paused`, `unauthorized`, `timeout`, ...)."""

    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(code if not message else f"{code}: {message}")
        self.code = code


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None  # urllib then raises the 3xx as an HTTPError, which the transport returns as a status


_OPENER = urllib.request.build_opener(_NoRedirect)


def urllib_transport(url: str, headers: dict, body: Optional[bytes], timeout: float) -> "tuple[int, str]":
    request = urllib.request.Request(url, data=body, headers=headers, method="GET" if body is None else "POST")
    try:
        with _OPENER.open(request, timeout=timeout) as response:  # noqa: S310 - http(s) URL from the user's own config
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", "replace")


def _parse_body(text: str, request_id: int) -> dict:
    """The JSON-RPC message answering `request_id`, from a JSON body or an SSE stream (which may open with
    notifications). Raises `bad_response` when there is none."""
    text = text.strip()
    if text.startswith(("event:", "data:", ":", "id:", "retry:")) or "\ndata:" in text:
        chunks = [line[5:].strip() for line in text.splitlines() if line.startswith("data:")]
    else:
        chunks = [text]
    for chunk in chunks:
        try:
            value = json.loads(chunk)
        except ValueError:
            continue
        if isinstance(value, dict) and value.get("id") == request_id and ("result" in value or "error" in value):
            return value
    raise TelarError("bad_response")


class TelarClient:
    def __init__(self, url: str, token: str, transport: Optional[Transport] = None) -> None:
        self._url, self._token = url, token
        self._transport = transport or urllib_transport

    def _headers(self, accept: str) -> dict:
        return {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
            "Accept": accept,
            "User-Agent": f"telar-hermes/{INTEGRATION_VERSION}",
        }

    def _send(self, url: str, headers: dict, body: Optional[bytes], timeout: float) -> "tuple[int, str]":
        outcome: dict[str, Any] = {}

        def run() -> None:
            try:
                outcome["value"] = self._transport(url, headers, body, timeout)
            except Exception as error:  # network failure; never include the request (it carries the token)
                outcome["error"] = type(error).__name__

        worker = _compat.spawn_context_thread(run, name="telar-call")
        worker.start()
        worker.join(timeout)  # total deadline, not just per-socket-operation
        if worker.is_alive():
            raise TelarError("timeout")
        if "error" in outcome:
            raise TelarError("unavailable", outcome["error"])
        try:
            status, text = outcome["value"]
            if not (isinstance(status, int) and isinstance(text, str)):
                raise TypeError
        except (TypeError, ValueError):
            raise TelarError("bad_response") from None
        if 300 <= status < 400:
            raise TelarError("redirect")
        return status, text

    def rest(self, path: str, payload: Optional[dict], timeout: float = 5.0) -> dict:
        """GET (no payload) or POST a Telar REST route next to the MCP endpoint. Errors carry only Telar's code."""
        base = self._url.rstrip("/").removesuffix("/mcp")
        body = None if payload is None else json.dumps(payload).encode()
        status, text = self._send(base + path, self._headers("application/json"), body, timeout)
        try:
            value = json.loads(text)
        except ValueError:
            value = None
        if status >= 400:
            error = value.get("error") or value.get("detail") if isinstance(value, dict) else None
            code = error.get("code") if isinstance(error, dict) else None
            raise TelarError(str(code or "http_error")[:60])
        if not isinstance(value, dict):
            raise TelarError("bad_response")
        return value

    def call(self, tool: str, arguments: Optional[dict] = None, timeout: float = 5.0) -> dict:
        """Call one tool and return its structured result; raise `TelarError` on any failure."""
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": arguments or {}}}).encode()
        status, text = self._send(self._url, self._headers("application/json, text/event-stream"), body, timeout)
        if status in (401, 403):
            raise TelarError("unauthorized")
        if status >= 400:
            raise TelarError("http_error", str(status))
        message = _parse_body(text, 1)
        if "error" in message:
            raise TelarError("rpc_error", str(message["error"].get("message", ""))[:120] if isinstance(message["error"], dict) else "")
        result = message.get("result")
        if not isinstance(result, dict):
            raise TelarError("bad_response")
        payload = result.get("structuredContent")
        if payload is None:
            try:
                payload = json.loads(result["content"][0]["text"])
            except (KeyError, IndexError, TypeError, ValueError):
                payload = None
        if isinstance(payload, dict) and isinstance(payload.get("error"), dict):
            raise TelarError(str(payload["error"].get("code", "tool_error")), str(payload["error"].get("message", ""))[:120])
        if result.get("isError") or not isinstance(payload, dict):
            raise TelarError("tool_error")
        return payload
