"""Reddit reads come from the shared Arctic Shift tool; a failed read raises."""
import importlib.util
import shutil
import sys
from pathlib import Path

import pytest

LIB = Path(__file__).resolve().parents[1] / "scripts" / "lib"
sys.path.insert(0, str(LIB))
import reddit_arctic as ra  # noqa: E402


def _get_factory(down=False):
    calls = []

    def _get(url):
        calls.append(url)
        if down:
            raise OSError("HTTP 500")
        return {"data": [{"id": "p1", "title": "t", "author": "someone", "subreddit": "OSINT",
                          "created_utc": 1700000000, "permalink": "/r/OSINT/comments/p1/t/"}]}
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
    assert out["posts"][0]["url"] == "https://www.reddit.com/r/OSINT/comments/p1/t/"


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
