"""`.telar/project.json` (committed, ID-only), the private path mapping (AP23), and project slug resolution (plan D3)."""

from __future__ import annotations

import json
import os
import re
import stat
import subprocess
from pathlib import Path
from typing import Optional

_SLUG = re.compile(r"[a-z0-9._-]{1,100}")
_FOLDER_ID = re.compile(r"[A-Za-z0-9_-]+")
MAPPING_LIMIT = 64 * 1024  # bytes; a larger private mapping file counts as absent


def _refuse(name: str) -> None:
    raise ValueError(f"not JSON: {name}")


def _load(path: Path, limit: int = 0) -> object:
    """Parsed JSON from a regular file, strict like JSON.parse (no NaN or Infinity). Raises OSError or ValueError."""
    info = os.stat(path)
    if not stat.S_ISREG(info.st_mode) or (limit and info.st_size > limit):
        raise ValueError("not a regular file, or too large")
    with open(path, "rb") as handle:
        raw = handle.read(limit + 1 if limit else -1)
    if limit and len(raw) > limit:
        raise ValueError("too large")
    return json.loads(raw.decode("utf-8"), parse_constant=_refuse)


def read_link(directory: Optional[str]) -> dict:
    if not directory:
        return {}
    try:
        value = _load(Path(directory, ".telar", "project.json"))
    except (OSError, ValueError, RecursionError):
        return {}
    return value if isinstance(value, dict) else {}


def memory_off(link: dict) -> bool:
    return link.get("memory") == "off"


def folder_id(link: dict) -> Optional[str]:
    value = link.get("folder_id")
    return value if isinstance(value, str) and _FOLDER_ID.fullmatch(value) else None


def mapping_file(environ: Optional[dict] = None) -> Optional[Path]:
    """`${XDG_CONFIG_HOME:-$HOME/.config}/telar/projects.json`, or None when neither variable gives a base."""
    env = os.environ if environ is None else environ
    base = env.get("XDG_CONFIG_HOME")
    if not base and env.get("HOME"):
        base = os.path.join(env["HOME"], ".config")
    return Path(base, "telar", "projects.json") if base else None


def read_mapping(environ: Optional[dict] = None) -> dict:
    """The `paths` object of the private mapping; {} when the file is absent, unreadable, oversized, or malformed."""
    path = mapping_file(environ)
    if path is None:
        return {}
    try:
        value = _load(path, MAPPING_LIMIT)
    except (OSError, ValueError, RecursionError):
        return {}
    paths = value.get("paths") if isinstance(value, dict) else None
    return paths if isinstance(paths, dict) else {}


def mapped_folder(directory: str, environ: Optional[dict] = None) -> Optional[str]:
    """The folder ID of the longest mapped directory that contains `directory` on whole path segments, or None.
    Keys and the directory are compared as resolved real paths. Invalid entries are skipped without a message."""
    paths = read_mapping(environ)
    if not paths or not directory or not os.path.isdir(directory):
        return None
    here = os.path.realpath(directory)
    best: Optional[tuple[int, str]] = None
    for key, folder in paths.items():
        try:
            if not isinstance(key, str) or not key.startswith("/") or not isinstance(folder, str) or not _FOLDER_ID.fullmatch(folder) or not os.path.isdir(key):
                continue
            real = os.path.realpath(key)
        except (OSError, ValueError):
            continue
        prefix = real if real.endswith("/") else real + "/"
        if (here == real or here.startswith(prefix)) and (best is None or len(real) > best[0]):
            best = (len(real), folder)
    return best[1] if best else None


def _git(directory: str, *args: str) -> str:
    try:
        done = subprocess.run(["git", "-C", directory, *args], capture_output=True, text=True, timeout=2)
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def repository_root(directory: str) -> str:
    return _git(directory, "rev-parse", "--show-toplevel") or directory


def derive_slug(directory: str, environ: Optional[dict] = None) -> Optional[str]:
    """The D3 name for a directory, ported from the Telar plugin's `scripts/project-link`: TELAR_PROJECT, the git
    origin name, the parent of the git common dir (so every worktree agrees), the top-level folder name, then
    `workstation` outside git. Lowercased; None when the result has characters outside `[a-z0-9._-]` or is too long."""
    env = os.environ if environ is None else environ
    slug = env.get("TELAR_PROJECT") or ""
    if not slug:
        origin = _git(directory, "remote", "get-url", "origin")
        if origin:
            slug = origin.rsplit("/", 1)[-1].rsplit(":", 1)[-1].removesuffix(".git")
    if not slug:
        common = _git(directory, "rev-parse", "--git-common-dir")
        if common:
            slug = os.path.basename(os.path.realpath(os.path.join(directory, common, "..")))
    if not slug:
        slug = os.path.basename(_git(directory, "rev-parse", "--show-toplevel"))
    slug = (slug or "workstation").lower()
    return slug if _SLUG.fullmatch(slug) else None


def resolve(directory: str, environ: Optional[dict] = None) -> "tuple[Optional[str], bool]":
    """`(project, memory_off)` for a working directory. `project` is, in order: the folder ID in
    `<git top-level>/.telar/project.json`, the folder ID of the private mapping that contains `directory`, the D3 slug,
    or None when the slug is unusable. `memory_off` is read from the same project.json."""
    link = read_link(repository_root(directory))
    return folder_id(link) or mapped_folder(directory, environ) or derive_slug(directory, environ), memory_off(link)


def resolve_slug(directory: str, environ: Optional[dict] = None) -> Optional[str]:
    return resolve(directory, environ)[0]
