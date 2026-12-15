"""While an exclusive profile runs, its colours are locked like its effect; otherwise colours apply."""

import os
import sys
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_api_access as base  # noqa: E402  (stubs Windows-only modules)

server = base.server
AUTH = {**base.HOST, server.TOKEN_HEADER: server.API_TOKEN}
COLORS = {"colors": [[1, 2, 3]] * 4}


def test_colour_writes_refused_while_exclusive_profile_runs():
    owner = next(iter(server.EXCLUSIVE_OWNERS.values()))
    with mock.patch.object(server, "exclusive_lock_owner", return_value=owner), \
            mock.patch.object(server.engine, "set_all_colors") as set_all, \
            mock.patch.object(server.engine, "set_zone_color") as set_zone:
        r = base.client().post("/api/color/all", json=COLORS, headers=AUTH)
        assert r.status_code == 409 and r.get_json()["locked"] and owner in r.get_json()["error"]
        r = base.client().post("/api/color/zone", json={"zone": 1, "r": 9, "g": 9, "b": 9}, headers=AUTH)
        assert r.status_code == 409
        set_all.assert_not_called()
        set_zone.assert_not_called()


def test_colour_writes_apply_otherwise():
    with mock.patch.object(server, "exclusive_lock_owner", return_value=None), \
            mock.patch.object(server.engine, "set_all_colors") as set_all, \
            mock.patch.object(server.handover, "take_control"), mock.patch.object(server.engine, "resume"), \
            mock.patch.object(server.state_mgr, "save_state"):
        r = base.client().post("/api/color/all", json=COLORS, headers=AUTH)
        assert r.status_code == 200
        set_all.assert_called_once()
