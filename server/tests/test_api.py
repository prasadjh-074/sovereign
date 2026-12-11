import json
import os
import time
import uuid
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest

URL = os.getenv("TEST_API_URL")
pytestmark = pytest.mark.skipif(not URL, reason="Set TEST_API_URL for a running integration stack")


@contextmanager
def c(name):
    with httpx.Client(base_url=URL, timeout=25) as client:
        if name:
            assert client.post("/api/session", json={"name": name}).status_code == 201
        yield client


def action(client, code, command, data, key=None, expect=200):
    response = client.post(f"/api/rooms/{code}/commands/{command}", json=data,
                           headers={"Idempotency-Key": key or uuid.uuid4().hex})
    assert response.status_code == expect, response.text
    return response.json()


def setup(host, guest, **config):
    response = host.post("/api/rooms", json={"name": "API integration", "seed": 11,
                                            "config": {"seconds": 0, **config}})
    assert response.status_code == 201, response.text
    code = response.json()["code"]
    response = guest.post(f"/api/rooms/{code}/join", json={})
    assert response.status_code == 200
    for client, country in [(host, "N01"), (guest, "N02")]:
        action(client, code, "select", {"country": country})
        action(client, code, "ready", {"ready": True})
    action(host, code, "start", {})
    return code


def test_simultaneous_commit_recovery_visibility_and_idempotency():
    with c("Ada API") as one, c("Bryn API") as two, c("Viewer API") as viewer, c(None) as outsider:
        code = setup(one, two)
        url = f"/api/rooms/{code}"
        assert outsider.get(url).status_code == 401
        assert viewer.get(url).status_code == 404
        assert viewer.post(url + "/join", json={"spectator": True}).status_code == 200
        action(viewer, code, "plan", {"turn": 1, "category": "budget", "value": "stimulus"}, expect=403)
        action(one, code, "message", {"turn": 1, "partners": ["N02"], "body": "Negotiation note"})
        assert two.get(url).json()["messages"][0]["body"] == "Negotiation note"
        assert viewer.get(url).json()["messages"] == []
        one_key, two_key = uuid.uuid4().hex, uuid.uuid4().hex
        with ThreadPoolExecutor(max_workers=2) as executor:
            a = executor.submit(action, one, code, "commit", {"turn": 1}, one_key)
            b = executor.submit(action, two, code, "commit", {"turn": 1}, two_key)
            assert {a.result()["turn"], b.result()["turn"]} == {1, 2}
        assert action(one, code, "commit", {"turn": 1}, one_key)["turn"] == 2
        assert action(two, code, "commit", {"turn": 1}, two_key)["turn"] == 2
        action(one, code, "commit", {"turn": 1}, expect=409)
        assert len(one.get(url + "/history").json()) == 1
        with httpx.Client(base_url=URL, cookies=two.cookies) as reconnect:
            assert reconnect.get(url).json()["nation"]["id"] == "N02"
            assert reconnect.get("/api/rooms").json()[0]["code"] == code


def test_deadline_resolves_without_player_submission():
    with c("Clock Host") as one, c("Clock Guest") as two:
        code = setup(one, two, seconds=2, turns=1)
        path = f"/api/rooms/{code}"
        deadline = time.monotonic() + 13
        while time.monotonic() < deadline:
            result = one.get(path).json()
            if result["status"] == "finished":
                assert len(result["history"]) == 1
                assert len(result["winner"]) == 24
                return
            time.sleep(.25)
        pytest.fail("Deadline did not resolve the quarter")


def test_private_notifications_and_assembly_debate():
    from websockets.sync.client import connect

    with c("Assembly Host") as one, c("Assembly Guest") as two, c("Assembly Viewer") as viewer:
        code = setup(one, two, assembly_power="advisory")
        path = f"/api/rooms/{code}"
        assert viewer.post(path + "/join", json={"spectator": True}).status_code == 200
        ws_path = (URL.replace("https://", "wss://").replace("http://", "ws://") + path + "/live")
        def cookie(client):
            return {"Cookie": "sovereign_session=" + client.cookies["sovereign_session"]}
        with connect(ws_path, additional_headers=cookie(two)) as diplomat, connect(ws_path, additional_headers=cookie(viewer)) as observer:
            assert json.loads(diplomat.recv(5))["events"] == ["connected"]
            assert json.loads(observer.recv(5))["events"] == ["connected"]
            action(one, code, "message", {"turn": 1, "partners": ["N02"], "body": "Private cargo details"})
            assert json.loads(diplomat.recv(5))["events"] == ["state_updated"]
            assert json.loads(diplomat.recv(5))["events"] == ["message_received"]
            assert json.loads(observer.recv(5))["events"] == ["state_updated"]
            with pytest.raises(TimeoutError):
                observer.recv(.3)
        item = action(one, code, "resolution", {"turn": 1, "title": "A relief fund", "type": "Relief fund", "target": "N02"})["resolutions"][0]
        action(two, code, "debate", {"turn": 1, "resolution": item["id"], "body": "The delegation supports the motion."})
        action(two, code, "vote", {"turn": 1, "resolution": item["id"], "position": "yes"})
        visitor = viewer.get(path).json()["resolutions"][0]
        assert visitor["debate"][0]["author"] == "N02"
        assert not visitor["votes"]
        action(one, code, "commit", {"turn": 1})
        item = action(two, code, "commit", {"turn": 1})["resolutions"][0]
        assert item["status"] in ("passed", "failed")
        assert item["votes"]["N02"] == "yes"
