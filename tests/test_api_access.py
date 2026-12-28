"""The local API answers only the native Studio: right host, no browser Origin, per-launch token.

Windows-only modules are stubbed, so this runs on any OS.
"""

import ctypes
import mimetypes
import os
import sys
import tempfile
import types
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

if not hasattr(ctypes, "windll"):
    ctypes.windll = mock.MagicMock()
mimetypes.init()  # before winreg is stubbed: mimetypes reads the registry on Windows
if "winreg" not in sys.modules:
    sys.modules["winreg"] = mock.MagicMock()

from nyxcore.api import server  # noqa: E402

HOST = {"Host": "127.0.0.1:54321"}


def client():
    return server.app.test_client()


def test_api_needs_the_token():
    assert client().get("/api/status", headers=HOST).status_code == 401
    ok = client().get("/api/status", headers={**HOST, server.TOKEN_HEADER: server.API_TOKEN})
    assert ok.status_code == 200
    assert "owner" in ok.get_json()


def test_wrong_token_is_refused():
    r = client().get("/api/status", headers={**HOST, server.TOKEN_HEADER: "nope"})
    assert r.status_code == 401


def test_stream_no_longer_takes_a_query_token():
    r = client().get(f"/api/stream?token={server.API_TOKEN}", headers=HOST)
    assert r.status_code == 401


def test_browser_pages_are_refused_even_with_the_token():
    for origin in ("http://127.0.0.1:54321", "https://evil.example"):
        r = client().get("/api/status", headers={**HOST, "Origin": origin, server.TOKEN_HEADER: server.API_TOKEN})
        assert r.status_code == 403


def test_other_hosts_are_refused():
    r = client().get("/api/status", headers={"Host": "evil.example", server.TOKEN_HEADER: server.API_TOKEN})
    assert r.status_code == 403


def test_no_web_page_is_served():
    assert client().get("/", headers=HOST).status_code == 404
    assert client().get("/static/js/app.js", headers=HOST).status_code == 404


def test_tests_never_open_the_real_profiles_or_settings():
    temp = os.path.realpath(tempfile.gettempdir())
    for path in (server.profiles_mgr.profiles_dir, server.state_mgr.config_dir, server.custom_effects.path):
        assert os.path.commonpath([temp, os.path.realpath(path)]) == temp, path
