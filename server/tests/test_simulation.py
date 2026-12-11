import copy
import json
import math
from collections import defaultdict

import pytest
from pydantic import ValidationError

from sovereign.ai import Legislation, local_advice, local_draft
from sovereign.catalog import RESOURCES
from sovereign.diplomacy import accept, make_contract, pay
from sovereign.engine import WorldShock, resolve
from sovereign.game import Config, Denied, command, view, validate_command
from sovereign.world import initial_state


def world(seed=8, **options):
    state = initial_state(seed, "fiction", Config(scenario="campaign", seconds=0, **options).rules())
    state["status"] = "active"
    state["players"] = {
        "one": {"name": "One", "country": "N01", "ready": True, "spectator": False},
        "two": {"name": "Two", "country": "N02", "ready": True, "spectator": False},
    }
    return state


def order(state, origin, counterpart, **options):
    details = {"partners": [counterpart], "type": "Trade", "resource": "oil", "quantity": 4,
               "payment": 3, "direction": "sell", "duration": 3, "penalty": 2,
               "termination": "Either party may give notice", "note": "", "technology": None}
    return make_contract(state, origin, details | options)


def state_checks(state, old):
    postings = defaultdict(float)
    for p in state["ledger"]:
        assert p["amount"] > 0
        postings[p["to"], p["unit"]] += p["amount"]
        postings[p["from"], p["unit"]] -= p["amount"]
    for cid, c in state["world"].items():
        for key, r in c["resources"].items():
            assert r["stock"] >= 0
            assert old[cid]["resources"][key]["stock"] + postings[cid, key] == pytest.approx(r["stock"], abs=.003)
            assert 0 <= r["shortage"] <= 100
        assert old[cid]["treasury"] + postings[cid, "credits"] == pytest.approx(c["treasury"], abs=.003)
        a = c["accounts"]
        assert c["gdp"] == pytest.approx(sum(a[k] for k in ("consumption", "investment", "government", "net_exports")), abs=.003)
        assert a["balance"] == pytest.approx(a["revenue"] - a["expenditure"] - a["interest"], abs=.003)
        assert c["gdp"] > 1 and c["treasury"] >= 0 and c["debt"] >= 0
        assert -2 <= c["inflation"] <= 18
        assert 2 <= c["unemployment"] <= 28
        assert all(math.isfinite(c[k]) for k in ("gdp", "debt", "approval", "growth"))
    for resource, price in state["prices"].items():
        assert RESOURCES[resource][1] * .35 <= price <= RESOURCES[resource][1] * 3


@pytest.mark.parametrize("seed", [4, 51, 309])
def test_campaigns_100_turns_reconcile_every_posting(seed):
    state = world(seed, event_probability=.7)
    changed = False
    for turn in range(1, 101):
        old_world = copy.deepcopy(state["world"])
        old_prices = dict(state["prices"])
        resolve(state, now=turn)
        state_checks(state, old_world)
        changed |= old_prices != state["prices"]
    assert state["turn"] == 101
    assert changed
    assert state["events"]


def test_seeded_resolution_is_replayable_after_database_json_round_trip():
    left = world()
    right = json.loads(json.dumps(left))
    for turn in range(1, 8):
        resolve(left, now=turn)
        resolve(right, now=turn)
        assert left == right


def test_resource_trade_moves_goods_and_money_to_opposite_parties():
    state = world()
    t = order(state, "N02", "N01")
    accept(state, t, "N01")
    old = copy.deepcopy(state["world"])
    resolve(state, now=0)
    assert t["status"] == "active"
    assert state["world"]["N01"]["resources"]["oil"]["imports"] == 4
    assert state["world"]["N02"]["resources"]["oil"]["exports"] == 4
    assert [p["unit"] for p in state["ledger"] if p["ref"] == t["id"]] == ["credits", "oil"]
    state_checks(state, old)


def test_insolvent_transfer_and_breach_preserve_inventory():
    state = world()
    t = order(state, "N02", "N01", quantity=250)
    accept(state, t, "N01")
    assert not pay(state, "N02", "N01", 10_000, "test")
    assert not state["ledger"]
    old_rep = state["world"]["N02"]["reputation"]
    resolve(state, now=0)
    assert t["status"] == "breached"
    assert not any(p["ref"] == t["id"] and p["unit"] == "oil" for p in state["ledger"])
    assert state["world"]["N02"]["reputation"] < old_rep


def test_policy_and_research_advance_on_schedule():
    state = world()
    c = state["world"]["N01"]
    c["research"] = 60
    data = {"turn": 1, "category": "policy", "value": "chip_subsidy"}
    command(state, "one", "one", "plan", validate_command("plan", data))
    command(state, "one", "one", "plan", validate_command("plan", data | {"category": "research", "value": "renewables"}))
    start = c["resources"]["chips"]["capacity"]
    resolve(state, now=0)
    assert c["policies"]["chip_subsidy"]["status"] == "implementing"
    assert "renewables" not in c["tech"]
    resolve(state, now=0)
    assert c["policies"]["chip_subsidy"]["status"] == "active"
    assert c["resources"]["chips"]["capacity"] == start + 12
    assert "renewables" in c["tech"]


def test_controller_hides_reserves_and_npc_memory_and_validates_ai_drafts():
    state = world()
    row = {"state": state, "host": "one", "code": "AABB22", "version": 1, "name": "Game"}
    contract = order(state, "N02", "N03")
    public = view(row, "one")
    assert "resources" not in public["countries"][1]
    assert "ai" not in public["nation"]
    assert contract not in public["treaties"]
    assert local_draft("Build semiconductor factories.").template == "chip_subsidy"
    assert local_advice(public["nation"], "oil").forecast
    with pytest.raises(ValidationError):
        Legislation.model_validate({"template": "unlimited_resources", "summary": "invalid"})
    with pytest.raises(Denied):
        validate_command("plan", {"turn": 1, "category": "investment", "value": "oil", "amount": -100})


def test_world_director_rejects_unbounded_shocks():
    valid = {"id": "E1", "turn": 1, "title": "Grid reliability", "cause": "Thin reserve margins.",
             "resource": "electricity", "countries": ["N01"], "effect": "supply_loss", "duration": 2, "severity": .20}
    assert WorldShock.model_validate(valid).severity == .20
    with pytest.raises(ValidationError):
        WorldShock.model_validate(valid | {"duration": 25, "severity": 1.4})
