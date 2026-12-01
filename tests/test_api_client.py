import pytest
import requests

from src.api_client import APIError, OpenWeatherMapClient


class Resp:
    def __init__(self, code, body=None, headers=None):
        self.status_code, self._body, self.headers = code, body or {}, headers or {}

    def json(self):
        return self._body


class FakeSession:
    def __init__(self, *responses):
        self.responses, self.calls = list(responses), 0

    def get(self, url, params=None, timeout=None):
        self.calls += 1
        r = self.responses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def client(session, **kw):
    sleeps = []
    c = OpenWeatherMapClient("SECRETKEY", session=session, sleep=sleeps.append, backoff_base=1, **kw)
    c.sleeps = sleeps
    return c


def test_success():
    c = client(FakeSession(Resp(200, {"name": "X"})))
    assert c.fetch_current("X") == {"name": "X"}


def test_retries_then_succeeds_with_backoff():
    s = FakeSession(Resp(500), Resp(429, headers={"Retry-After": "5"}), Resp(200, {"ok": 1}))
    c = client(s)
    assert c.fetch_current("X") == {"ok": 1}
    assert s.calls == 3
    assert c.sleeps == [1, 5]          # 2**0, then Retry-After beats 2**1


def test_invalid_key_does_not_retry():
    s = FakeSession(Resp(401))
    with pytest.raises(APIError, match="Invalid API key"):
        client(s).fetch_current("X")
    assert s.calls == 1


def test_city_not_found():
    with pytest.raises(APIError, match="not found"):
        client(FakeSession(Resp(404))).fetch_current("Nowhere")


def test_timeouts_exhaust_retries_and_hide_key():
    s = FakeSession(*[requests.Timeout("x SECRETKEY y")] * 4)
    c = client(s, max_retries=3)
    with pytest.raises(APIError) as e:
        c.fetch_current("X")
    assert s.calls == 4 and "SECRETKEY" not in str(e.value)


def test_missing_key_rejected():
    with pytest.raises(APIError):
        OpenWeatherMapClient("")
