"""Reddit reads come from the shared Arctic Shift tool; a failed read raises."""
import importlib.util
import shutil
import sys
import urllib.parse
from pathlib import Path

import pytest

LIB = Path(__file__).resolve().parents[1] / "scripts" / "lib"
sys.path.insert(0, str(LIB))
import reddit_arctic as ra  # noqa: E402


# No `permalink`: the archive's documented field list has none.
ROWS = {
    "posts": {"id": "p1", "title": "t", "selftext": "", "author": "someone", "score": 4,
              "subreddit": "OSINT", "created_utc": 1700000000, "num_comments": 2,
              "url": "https://example.com/elsewhere"},
    "comments": {"id": "c1", "body": "a reply", "author": "someone", "score": 7,
                 "subreddit": "OSINT", "created_utc": 1700000001, "link_id": "t3_p9",
                 "parent_id": "t3_p9"},
}
POST_URL = "https://www.reddit.com/r/OSINT/comments/p1/"
REPLY_URL = "https://www.reddit.com/r/OSINT/comments/p9/_/c1/"


def _get_factory(down=False):
    calls = []

    def _get(url):
        calls.append(url)
        if down:
            raise OSError("HTTP 500")
        # Only the fields the URL asks for come back, as from the real archive. A
        # fake that returned whole rows hid a reader that asked for no author, no
        # score and no link, so a saved history had an empty urls.tsv (2026-12-24).
        parts = urllib.parse.urlsplit(url)
        row = ROWS["posts" if "/posts/" in parts.path else "comments"]
        asked = dict(urllib.parse.parse_qsl(parts.query)).get("fields")
        keep = asked.split(",") if asked else list(row)
        return {"data": [{k: row[k] for k in keep if k in row}]}
    return _get, calls


def test_the_reads_are_the_shared_tools_own():
    assert Path(ra._shared.__file__).parts[-3:] in (
        ("kipi-core", "reddit_arctic", "transport.py"), ("lib", "arctic_shared", "transport.py"))
    assert ra.recent is ra._shared.recent and ra.comments is ra._shared.comments


def test_user_history_asks_arctic_and_keeps_one_shape():
    _get, calls = _get_factory()
    out = ra.user_history("u/someone", _get=_get)
    assert out["mirror"] == "arctic"
    assert all("arctic-shift" in c and "author=someone" in c for c in calls)
    assert out["posts"][0]["author"] == "someone"
    assert out["posts"][0]["url"] == POST_URL
    assert (out["comments"][0]["url"], out["comments"][0]["score"]) == (REPLY_URL, 7)


def test_a_saved_user_history_names_every_url_and_author(monkeypatch, tmp_path):
    """The evidence file, through the real command. It exited 0 and wrote none."""
    spec = importlib.util.spec_from_file_location("reddit_cli", LIB.parent / "reddit-arctic.py")
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)
    _get, _calls = _get_factory()
    real = ra.user_history
    monkeypatch.setattr(cli.ra, "user_history", lambda name, **kw: real(name, _get=_get, **kw))
    # This file ships in two repos whose commands resolve the case folder by
    # different names; each patch is a no-op in the other.
    monkeypatch.setattr(cli, "resolve_case_dir", lambda case: (case, tmp_path), raising=False)
    monkeypatch.setattr(cli, "collector_gate", lambda tool, case: tmp_path, raising=False)
    monkeypatch.setattr(sys, "argv", ["reddit-arctic.py", "user", "someone", "--case", "c"])
    assert cli.main() == 0
    [tsv] = tmp_path.rglob("urls.tsv")
    rows = [line.split("\t") for line in tsv.read_text().splitlines()]
    assert [r[0] for r in rows] == [POST_URL, REPLY_URL]
    assert {r[3] for r in rows} == {"someone"}


def test_arctic_down_raises_and_asks_nobody_else():
    _get, calls = _get_factory(down=True)
    with pytest.raises(ra.RedditFetchFailed, match="HTTP 500"):
        ra.user_history("someone", _get=_get)
    assert calls and all("arctic-shift" in c for c in calls)


def test_an_unrecognised_body_is_a_failure():
    with pytest.raises(ra.RedditFetchFailed):
        ra.user_history("someone", _get=lambda url: {"error": "x"})


def test_the_published_kit_finds_its_copy_with_no_plugins_directory(tmp_path):
    """The public kit ships skills/ alone. Without this the publish would hand
    every user a module that cannot import."""
    lib = tmp_path / "skills" / "osint" / "scripts" / "lib"
    (lib / "arctic_shared").mkdir(parents=True)
    shutil.copy(LIB / "reddit_arctic.py", lib)
    shutil.copy(ra._shared.__file__, lib / "arctic_shared" / "transport.py")
    spec = importlib.util.spec_from_file_location("kit_reddit_arctic", lib / "reddit_arctic.py")
    kit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(kit)
    assert Path(kit._shared.__file__) == (lib / "arctic_shared" / "transport.py").resolve()
