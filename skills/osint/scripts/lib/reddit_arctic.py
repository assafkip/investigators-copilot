"""Reddit reads for the OSINT belt, through the shared Arctic Shift tool.

One source. This file used to be a copy of the shared tool with two more routes
bolted on, PullPush and Reddit's own RSS feed. Both went on 2026-12-24, when the
shared tool became the only Reddit source for automated work, and the copy went
with them: what is left is the lookup and one record shape.

A FAILED READ RAISES RedditFetchFailed with the reason. It never returns an
empty list, because an empty list is what "no public activity" looks like.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load_transport():
    """The shared transport.py, loaded by path: this module already owns the
    top-level name `reddit_arctic`, so a plain import would find itself. The
    published kit has no plugins/ directory; its publisher puts the same file in
    arctic_shared/ beside this one."""
    places = [HERE / "arctic_shared" / "transport.py"]
    places += [p / "plugins" / "kipi-core" / "reddit_arctic" / "transport.py"
               for p in HERE.parents]
    for path in places:
        if path.is_file():
            spec = importlib.util.spec_from_file_location("_osint_arctic_transport", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module
    raise ImportError("no shared reddit_arctic/transport.py at or above %s" % HERE)


_shared = _load_transport()

RedditFetchFailed = _shared.RedditFetchFailed
ReadDeadlineExceeded = _shared.ReadDeadlineExceeded
DEFAULT_TIMEOUT = _shared.DEFAULT_TIMEOUT
MAX_LIMIT = _shared.MAX_LIMIT
comments = _shared.comments
link_id_from_permalink = _shared.link_id_from_permalink
normalize = _shared.normalize
recent = _shared.recent


def _clean_user(username: str) -> str:
    return (username or "").strip().lstrip("/").removeprefix("u/").removeprefix("user/").strip("/")


def user_history(username: str, *, max_items: int = 100,
                 timeout: int = DEFAULT_TIMEOUT, _opener=None, _get=None) -> dict:
    """Posts and comments by one author: {"posts": [...], "comments": [...],
    "mirror": "arctic"}. Empty lists mean the archive ANSWERED and holds nothing."""
    raw = _shared.author_items(_clean_user(username), limit=min(max_items, MAX_LIMIT),
                               timeout=timeout, _opener=_opener, _get=_get)
    return {kind: [dict(normalize(r), mirror="arctic") for r in raw[kind]]
            for kind in ("posts", "comments")} | {"mirror": "arctic"}
