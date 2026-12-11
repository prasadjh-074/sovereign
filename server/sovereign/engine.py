import random
import time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .catalog import RESOURCES, VICTORY
from .diplomacy import bounded, nominate_npc_actions, pay, reminder, respond_to_messages, settle_contracts
from .economy import accounts, politics, price_market, process_actions, produce, use_resources

HISTORY_FIELDS = ("gdp", "growth", "inflation", "unemployment", "debt", "approval", "stability")
EVENT_TEMPLATES = {
    "oil": ("Energy supply crunch", "Underinvestment and thin crude inventories leave refiners exposed."),
    "electricity": ("Grid reliability warning", "Limited reserve margins strain the regional electricity network."),
    "food": ("Agricultural shortfall", "Weak reserves leave food producers exposed to disruption."),
    "chips": ("Semiconductor supply disruption", "Low chip inventories expose manufacturers to supply interruptions."),
    "water": ("Regional water stress", "Water demand is outpacing dependable replenishment."),
    "machinery": ("Industrial maintenance backlog", "Strained machinery reserves are delaying replacement of critical equipment."),
}


class WorldShock(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^E\d+$")
    turn: int = Field(ge=1)
    title: str = Field(min_length=4, max_length=110)
    cause: str = Field(min_length=8, max_length=200)
    resource: str
    countries: list[str] = Field(min_length=1, max_length=6)
    effect: Literal["supply_loss", "supply_gain", "credit"]
    duration: int = Field(ge=1, le=3)
    severity: float = Field(ge=.05, le=.35)

    @field_validator("resource")
    @classmethod
    def known_resource(cls, value):
        if value not in RESOURCES:
            raise ValueError("Select an existing resource.")
        return value


def scores(c):
    return dict(zip(VICTORY, (
        bounded(60 + 88 * (c["gdp"] / c["initial_gdp"] - 1) - c["inflation"] * 1.5),
        bounded(c["influence"] * .53 + c["reputation"] * .47),
        bounded(c["research"] * .66 + len(c["tech"]) * 3.4),
        bounded((100 - c["emissions"]) * .56 + c["energy"] * .44),
        bounded(c["quality"] * .5 + (100 - c["inequality"]) * .18 + c["approval"] * .32),
        bounded(c["energy"] * .35 + c["food"] * .35 + c["stability"] * .30),
    )))


def set_deadline(state, now=None):
    length = state["config"]["seconds"]
    state["deadline"] = (now if now is not None else time.time()) + length if length else None


def resolve_assembly(state, rng, humans):
    world = state["world"]
    for item in state["resolutions"].values():
        if item["status"] != "open" or item["turn"] > state["turn"]:
            continue
        for cid, c in world.items():
            if cid in humans:
                continue
            target = item["target"]
            relation = c["ai"]["relationships"].get(target, 50)
            if item["type"] == "Relief fund":
                score = 55 + (relation - 50) * .5 - (12 if c["treasury"] < 30 else 0)
            elif item["type"] == "Trade restriction":
                active_trade = any(t["resource"] and t["status"] == "active" and {cid, target}.issubset(t["parties"])
                                   for t in state["treaties"].values())
                score = 50 - (relation - 48) * .7 - (25 if active_trade else 0) + world[target]["tension"] * .3
            else:
                score = 68 - c["tension"] * .3
            item["votes"][cid] = "yes" if rng.uniform(28, 76) < score else "no"
        yes = list(item["votes"].values()).count("yes")
        no = list(item["votes"].values()).count("no")
        base = yes + no
        threshold = state["config"]["voting"]
        passed = base >= len(world) // 2 and (yes * 2 > base if threshold == "majority" else yes * 3 >= base * 2)
        item["status"] = "passed" if passed else "failed"
        item["tally"] = {"yes": yes, "no": no}
        if passed and state["config"]["assembly_power"] == "binding":
            if item["type"] == "Relief fund":
                for cid, c in world.items():
                    if cid != item["target"] and item["votes"].get(cid) == "yes":
                        pay(state, cid, item["target"], min(2, c["treasury"]), item["id"])
            elif item["type"] == "Trade restriction":
                for cid in world:
                    if cid != item["target"] and item["votes"].get(cid) == "yes":
                        state["restrictions"].append({"source": cid, "target": item["target"],
                                                      "kind": "sanctions", "until": state["turn"] + 2})
            else:
                for c in world.values():
                    c["tension"] = bounded(c["tension"] - 5)
        reminder(state, item["id"], f"Assembly {item['status']} “{item['title']}”", f"The assembled nations voted {yes}–{no}.", "Assembly")


def world_director(state, rng):
    world = state["world"]
    turn = state["turn"]
    if rng.random() >= state["config"]["event_probability"]:
        return
    key = max(EVENT_TEMPLATES, key=lambda k: sum(c["resources"][k]["shortage"] for c in world.values()) +
              rng.random() * 460)
    exposed = sorted(world, key=lambda cid: world[cid]["resources"][key]["stock"] / world[cid]["resources"][key]["need"])[:6]
    affected = sorted(rng.sample(exposed, 3))
    title, reason = EVENT_TEMPLATES[key]
    effect = "supply_loss"
    counterplay = "Reserves and import contracts can cushion the shock."
    credit_risk = sorted(cid for cid, c in world.items() if c["debt"] > c["gdp"] * .72 and c["inflation"] > 3.4)
    researchers = sorted(cid for cid, c in world.items() if c["research"] > 74 and "manufacturing" in c["tech"])
    if len(credit_risk) >= 3 and rng.random() < .28:
        affected = sorted(rng.sample(credit_risk, 3))
        title, reason, effect = "Credit markets tighten", "High debt and price pressure have raised lender risk.", "credit"
        counterplay = "A lower expenditure stance or additional liquidity can cushion the fiscal shock."
    elif len(researchers) >= 3 and rng.random() < .32:
        affected = sorted(rng.sample(researchers, 3))
        title, key, effect = "Advanced manufacturing breakthrough", "machinery", "supply_gain"
        reason = "Existing manufacturing research improved industrial yields across multiple labs."
        counterplay = "Manufacturers still need steel, chips and electricity to reach the higher output target."
    event = WorldShock(id=f"E{turn}", turn=turn, title=title, cause=reason, resource=key, effect=effect,
                       countries=affected, duration=rng.randint(1, 3), severity=round(rng.uniform(.10, .27), 2))
    state["events"].append(event.model_dump())
    reminder(state, event.id, title, reason + " Effects begin next quarter. " + counterplay, "World")


def resolve(state, now=None):
    """Advance one quarter. The caller owns the transaction and turn lock."""
    turn = state["turn"]
    rng = random.Random(f"{state['seed']}:{turn}")
    world = state["world"]
    humans = {p["country"] for p in state["players"].values() if p["country"]}
    state["ledger"] = []
    for t in state["treaties"].values():
        if t["status"] == "proposed" and turn - t["turn"] >= 4:
            t["status"] = "expired"
    for c in world.values():
        c.update({"report": [], "exports_value": 0, "imports_value": 0,
                  "accounts": {"investment_outlay": 0, "policy_outlay": 0, "policy_pressure": 0}})
        for r in c["resources"].values():
            r.update({"opening": r["stock"], "imports": 0, "exports": 0, "industrial_use": 0})
    nominate_npc_actions(state, rng, humans)
    respond_to_messages(state, humans)
    for cid, c in world.items():
        process_actions(state, c, state["actions"].get(cid, {}))
    resolve_assembly(state, rng, humans)
    settle_contracts(state)
    effects = {}
    credit_stress = {}
    for e in state["events"]:
        if e["turn"] < turn <= e["turn"] + e["duration"]:
            for cid in e["countries"]:
                effect = e.get("effect", "supply_loss")
                if effect == "credit":
                    credit_stress[cid] = min(.35, credit_stress.get(cid, 0) + e["severity"])
                    world[cid]["report"].append(f"{e['title']} raised financing costs and restrained investment.")
                    continue
                key = (cid, e["resource"])
                direction = 1 if effect == "supply_gain" else -1
                effects[key] = max(.55, min(1.45, effects.get(key, 1) * (1 + direction * e["severity"])))
                change = "boosted" if direction > 0 else "reduced"
                world[cid]["report"].append(f"{e['title']} {change} potential {RESOURCES[e['resource']][0]} output.")
    for cid, c in world.items():
        produce(state, c, effects)
        use_resources(state, c)
    price_market(state)
    for c in world.values():
        accounts(state, c, credit_stress.get(c["id"], 0))
        politics(state, c)
        if state["config"]["conflict"] and c["tension"] > 25:
            risk = (c["tension"] - 25) / 180
            if rng.random() < risk:
                penalty = max(2, round((80 - c["defense"] * .65) / 8, 2))
                pay(state, c["id"], "emergency response", min(c["treasury"], penalty), "regional confrontation")
                c["quality"] = bounded(c["quality"] - penalty * .6)
                c["tension"] = bounded(c["tension"] - 5)
                c["report"].append("A regional confrontation imposed emergency costs and reduced quality of life.")
                reminder(state, f"crisis:{c['id']}:{turn}", f"{c['name']} reports a regional confrontation",
                         "Emergency response costs and civilian disruption reduced quality of life.", "World")
        c["tension"] = bounded(c["tension"] - .3)
    world_director(state, rng)
    key = max(state["changes"], key=lambda k: abs(state["changes"][k]))
    change = state["changes"][key]
    reminder(state, f"market:{turn}:{key}",
             f"{RESOURCES[key][0]} {'rises' if change >= 0 else 'falls'} {abs(change):.1f}% as global markets settle",
             "The market cleared using reported global output, industrial consumption, household demand and stockpiles.", "Markets")
    state["history"].append({"turn": turn, "prices": dict(state["prices"]),
                             "countries": {k: {field: c[field] for field in HISTORY_FIELDS} for k, c in world.items()},
                             "headlines": [n["title"] for n in state["news"] if n["turn"] == turn]})
    state["history"] = state["history"][-40:]
    state["news"] = state["news"][-90:]
    state["events"] = state["events"][-50:]
    max_turns = state["config"]["turns"]
    if max_turns and turn >= max_turns:
        selected = state["config"]["victory"]
        state["winner"] = sorted(
            [{"country": cid, "scores": scores(c), "score": round(sum(scores(c)[v] for v in selected) / len(selected), 2)}
             for cid, c in world.items()], key=lambda x: (-x["score"], x["country"]))
        state["status"] = "finished"
        state["deadline"] = None
    else:
        state["turn"] += 1
        set_deadline(state, now)
    state["actions"] = {}
    state["committed"] = {}
