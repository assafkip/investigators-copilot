"""CLI argument checks for osint-tool.py: --timeout must be a positive bounded duration."""
import sys

import pytest

from _script_loader import load_script

osint_tool = load_script("osint-tool.py", "osint_tool")


class FakeAdapter:
    def __init__(self):
        self.calls = []

    def run(self, query, mode=None, timeout=60):
        self.calls.append((query, mode, timeout))
        return []


@pytest.mark.parametrize("value", ["0", "-1", "-60", "3601", "999999"])
def test_timeout_out_of_range_is_a_usage_error(monkeypatch, capsys, value):
    fake = FakeAdapter()
    monkeypatch.setattr(osint_tool.registry, "get_adapter", lambda slug: fake)
    monkeypatch.setattr(sys, "argv", ["osint-tool.py", "rdap", "example.com", "--timeout", value])
    with pytest.raises(SystemExit) as exc:
        osint_tool.main()
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert "argument --timeout" in err and "between 1 and 3600" in err
    assert fake.calls == []


@pytest.mark.parametrize("value", ["1", "60", "3600"])
def test_valid_timeout_reaches_the_adapter(monkeypatch, value):
    fake = FakeAdapter()
    monkeypatch.setattr(osint_tool.registry, "get_adapter", lambda slug: fake)
    monkeypatch.setattr(sys, "argv", ["osint-tool.py", "rdap", "example.com", "--timeout", value])
    assert osint_tool.main() == 0
    assert fake.calls == [("example.com", None, int(value))]
