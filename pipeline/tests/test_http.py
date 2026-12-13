import pytest
import requests

from zadly_pipeline import http


class FlakySession:
    """Fails to connect [fails] times, then answers 200."""

    def __init__(self, fails):
        self.fails, self.calls, self.headers = fails, 0, {}

    def get(self, url, params=None, timeout=None):
        self.calls += 1
        if self.calls <= self.fails:
            raise requests.ConnectionError("Network is unreachable")
        r = requests.Response()
        r.status_code, r._content = 200, b"{}"
        r.headers["Content-Type"] = "text/plain"
        return r


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(http.time, "sleep", lambda s: None)


def test_retries_after_connection_errors():
    s = FlakySession(fails=2)
    r = http.Client(min_interval=0, session=s).get("https://example.org")
    assert r.status_code == 200 and s.calls == 3


def test_gives_up_after_max_tries():
    s = FlakySession(fails=10)
    with pytest.raises(requests.ConnectionError):
        http.Client(min_interval=0, max_tries=3, session=s).get("https://example.org")
    assert s.calls == 3
