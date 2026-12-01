import pytest

from giavang import db


class FakeResp:
    ok, status_code, text = True, 201, ""

    def json(self):
        return [{"key": "fail:DOJI", "value": 1}]


@pytest.fixture
def calls(monkeypatch):
    log = []
    monkeypatch.setattr(db.requests, "post", lambda url, **kw: log.append((url, kw)) or FakeResp())
    monkeypatch.setattr(db.requests, "get", lambda url, **kw: log.append((url, kw)) or FakeResp())
    monkeypatch.setenv("SUPABASE_URL", "https://abc.supabase.co/")
    return log


def test_new_secret_key_only_in_apikey_header(calls, monkeypatch):
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "sb_secret_xyz")
    assert db.select("state") == [{"key": "fail:DOJI", "value": 1}]
    url, kw = calls[0]
    assert url == "https://abc.supabase.co/rest/v1/state"
    assert kw["headers"]["apikey"] == "sb_secret_xyz" and "Authorization" not in kw["headers"]


def test_legacy_jwt_key_adds_bearer(calls, monkeypatch):
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "eyJhbGciOi.legacy")
    db.select("latest")
    assert calls[0][1]["headers"]["Authorization"] == "Bearer eyJhbGciOi.legacy"


def test_insert_and_upsert(calls, monkeypatch):
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "sb_secret_xyz")
    db.insert("price_log", [])  # rỗng → không gọi mạng
    db.insert("price_log", [{"a": 1}])
    db.insert("latest", [{"a": 1}], upsert=True)
    assert len(calls) == 2
    assert calls[0][1]["headers"]["Prefer"] == "return=minimal"
    assert calls[1][1]["headers"]["Prefer"] == "return=minimal,resolution=merge-duplicates"


def test_http_error_raises_with_body(monkeypatch):
    class Bad(FakeResp):
        ok, status_code, text = False, 401, '{"message":"Invalid API key"}'
        request = type("R", (), {"method": "GET"})()
        url = "https://abc.supabase.co/rest/v1/state"

    monkeypatch.setenv("SUPABASE_URL", "https://abc.supabase.co")
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "sb_secret_bad")
    monkeypatch.setattr(db.requests, "get", lambda url, **kw: Bad())
    with pytest.raises(RuntimeError, match="401.*Invalid API key"):
        db.select("state")
