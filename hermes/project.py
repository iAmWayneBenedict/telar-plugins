"""`.telar/project.json` (committed, ID-only) and project slug resolution (plan D3)."""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Optional

_SLUG = re.compile(r"[a-z0-9._-]{1,100}")


def read_link(directory: Optional[str]) -> dict:
    if not directory:
        return {}
    try:
        value = json.loads((Path(directory) / ".telar" / "project.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def memory_off(link: dict) -> bool:
    return link.get("memory") == "off"


def folder_id(link: dict) -> Optional[str]:
    value = link.get("folder_id")
    return value if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]+", value) else None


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
    """`(project, memory_off)` for a working directory. `project` is the linked folder ID from
    `<git top-level>/.telar/project.json`, else the D3 slug, else None when the slug is unusable."""
    link = read_link(repository_root(directory))
    return folder_id(link) or derive_slug(directory, environ), memory_off(link)


def resolve_slug(directory: str, environ: Optional[dict] = None) -> Optional[str]:
    return resolve(directory, environ)[0]
