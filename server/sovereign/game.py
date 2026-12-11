"""Room state transitions and public/private views."""
import secrets
import time
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from .catalog import POLICIES, RESOURCES, SCENARIOS, TECH, TREATIES, VICTORY
from .diplomacy import accept, bounded, make_contract, reminder
from .economy import BUDGETS
from .engine import scores, set_deadline

Nation = Annotated[str, Field(pattern=r"^N\d{2}$")]
ShortText = Annotated[str, Field(max_length=180)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Config(Model):
    mode: Literal["fiction", "earth"] = "fiction"
    scenario: Literal["quick", "standard", "campaign"] = "quick"
    seconds: int | None = Field(None, ge=0, le=3600)
    turns: int | None = Field(None, ge=0, le=120)
    seats: int = Field(12, ge=2, le=12)
    elections: bool = True
    conflict: bool = False
    training: bool = False
    event_probability: float = Field(.48, ge=0, le=1)
    voting: Literal["majority", "supermajority"] = "majority"
    assembly_power: Literal["advisory", "binding"] = "binding"
    victory: list[str] = Field(default_factory=lambda: list(VICTORY), min_length=1, max_length=len(VICTORY))

    @field_validator("victory")
    @classmethod
    def valid_victory(cls, value):
        if len(set(value)) != len(value) or any(v not in VICTORY for v in value):
            raise ValueError("Choose known victory paths, with no repeats.")
        return value

    def rules(self):
        turns, seconds = SCENARIOS[self.scenario]
        return self.model_dump() | {"turns": turns if self.turns is None else self.turns,
                                    "seconds": seconds if self.seconds is None else self.seconds}


class Empty(Model):
    pass


class Select(Model):
    country: Nation


class Ready(Model):
    ready: bool


class Commit(Model):
    turn: int = Field(ge=1)


class Plan(Commit):
    category: Literal["budget", "research", "policy", "investment"]
    value: str | None = Field(None, max_length=30)
    amount: float = Field(0, ge=0, le=100, multiple_of=.001)


class Treaty(Commit):
    partners: list[Nation] = Field(min_length=1, max_length=11)
    type: str = Field(max_length=24)
    resource: str | None = Field(None, max_length=20)
    quantity: float = Field(0, ge=0, le=300, multiple_of=.001)
    payment: float = Field(0, ge=0, le=500, multiple_of=.001)
    duration: int = Field(3, ge=1, le=12)
    direction: Literal["buy", "sell"] = "sell"
    termination: Literal["Either party may give notice", "Mutual consent only"] = "Either party may give notice"
    penalty: float = Field(0, ge=0, le=50, multiple_of=.001)
    technology: str | None = Field(None, max_length=25)
    note: ShortText = ""
    previous: str | None = Field(None, max_length=32)


class Decision(Commit):
    treaty: str = Field(max_length=32)
    decision: Literal["accept", "reject", "cancel"]


class Message(Commit):
    partners: list[Nation] = Field(min_length=1, max_length=11)
    body: str = Field(min_length=1, max_length=600)


class Resolution(Commit):
    title: str = Field(min_length=4, max_length=90)
    type: Literal["Relief fund", "Trade restriction", "Emergency summit"]
    target: Nation
    text: ShortText = ""


class Debate(Commit):
    resolution: str = Field(max_length=32)
    body: str = Field(min_length=1, max_length=600)


class Vote(Commit):
    resolution: str = Field(max_length=32)
    position: Literal["yes", "no", "abstain"]


class Restriction(Commit):
    target: Nation
    kind: Literal["sanctions", "embargo"]
    duration: int = Field(3, ge=1, le=8)


COMMANDS = {"configure": Config, "select": Select, "ready": Ready, "start": Empty,
            "commit": Commit, "unlock": Commit, "plan": Plan, "treaty": Treaty, "decision": Decision,
            "message": Message, "resolution": Resolution, "debate": Debate, "vote": Vote, "restrict": Restriction}


class Denied(ValueError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def queue_action(state, c, data):
    category, value, amount = data["category"], data["value"], data["amount"]
    cid = c["id"]
    actions = state["actions"].setdefault(cid, {"investments": {}})
    if category == "investment":
        if value not in RESOURCES:
            raise Denied("Choose a listed resource.")
        if amount:
            actions["investments"][value] = amount
        else:
            actions["investments"].pop(value, None)
    elif value is None:
        actions.pop(category, None)
    elif category == "budget" and value in BUDGETS:
        actions[category] = value
    elif category == "policy" and value in POLICIES:
        p = POLICIES[value]
        if value in c["policies"] or c["research"] < p[4]:
            raise Denied("Policy already in effect or research prerequisite unmet.")
        actions[category] = value
    elif category == "research" and value in TECH:
        tech = TECH[value]
        if value in c["tech"] or value in c["projects"] or c["research"] < tech[3] or (tech[4] and tech[4] not in c["tech"]):
            raise Denied("Research already underway or prerequisites unmet.")
        actions[category] = value
    else:
        raise Denied("Unknown action.")
    total = sum(actions["investments"].values())
    if actions.get("policy"):
        total += POLICIES[actions["policy"]][2]
    if actions.get("research"):
        total += TECH[actions["research"]][1]
    if total > c["treasury"]:
        raise Denied("The queued actions exceed your available treasury.")


def opening_proposals(state):
    humans = {p["country"] for p in state["players"].values() if p["country"]}
    for cid in sorted(humans):
        c = state["world"][cid]
        key = min(c["resources"], key=lambda k: c["resources"][k]["production"] / c["resources"][k]["need"])
        candidates = [x for x in state["world"].values() if x["id"] not in humans]
        seller = max(candidates, key=lambda x: x["resources"][key]["stock"] / x["resources"][key]["need"])
        quantity = min(16, round(c["resources"][key]["need"] * .60, 1))
        make_contract(state, seller["id"], {"partners": [cid], "direction": "sell", "type": "Trade",
                     "resource": key, "quantity": quantity, "payment": round(quantity * state["prices"][key] / 100, 2),
                     "duration": 3, "penalty": 2, "technology": None, "termination": "Either party may give notice",
                     "note": "Opening offer at the current market price."})


def validate_command(kind, body):
    if kind not in COMMANDS:
        raise Denied("Unknown action.", 404)
    try:
        return COMMANDS[kind].model_validate(body)
    except ValidationError as err:
        raise Denied(err.errors()[0]["msg"], 422) from None


def command(state, host, actor, kind, body):
    player = state["players"].get(actor)
    if not player:
        raise Denied("Room membership required.", 403)
    cid = player["country"]
    if kind in ("configure", "select", "ready", "start"):
        if state["status"] != "lobby":
            raise Denied("The session has started.", 409)
        if player["spectator"]:
            raise Denied("Spectators cannot configure the game.", 403)
        if kind in ("configure", "start") and actor != host:
            raise Denied("Only the host can do that.", 403)
        if kind == "configure":
            new = body.rules()
            if new["mode"] != state["mode"] or new["training"] != state["config"]["training"]:
                raise Denied("World and training mode are set when the room is created.")
            if new["seats"] < sum(not p["spectator"] for p in state["players"].values()):
                raise Denied("There are more seated players than the new limit.")
            state["config"] = new
        elif kind == "select":
            if body.country not in state["world"] or any(p["country"] == body.country and key != actor for key, p in state["players"].items()):
                raise Denied("This country is already claimed or unavailable.", 409)
            player.update(country=body.country, ready=False)
        elif kind == "ready":
            if not cid:
                raise Denied("Choose a country first.")
            player["ready"] = body.ready
        else:
            seated = [p for p in state["players"].values() if not p["spectator"]]
            if len(seated) < (1 if state["config"]["training"] else 2) or any(not p["ready"] or not p["country"] for p in seated):
                raise Denied("Every seated player needs a country and ready status before launch.")
            state["status"] = "active"
            set_deadline(state)
            opening_proposals(state)
        return False
    if state["status"] != "active" or body.turn != state["turn"]:
        raise Denied("The requested quarter is closed.", 409)
    if state["deadline"] is not None and state["deadline"] <= time.time():
        raise Denied("The quarter deadline has passed.", 409)
    if not cid or player["spectator"]:
        raise Denied("Spectators cannot issue national actions.", 403)
    if state["committed"].get(cid) and kind not in ("commit", "unlock"):
        raise Denied("Unlock your turn before making changes.", 409)
    data = body.model_dump(exclude={"turn"})
    c = state["world"][cid]
    if kind in ("commit", "unlock"):
        state["committed"][cid] = kind == "commit"
        return kind == "commit" and all(state["committed"].get(p["country"]) for p in state["players"].values() if not p["spectator"])
    if kind == "plan":
        queue_action(state, c, data)
    elif kind == "treaty":
        if body.type == "Loan" and body.duration < 2:
            raise Denied("Loans require at least two quarters.")
        if body.type == "Technology license" and body.duration != 1:
            raise Denied("A technology license settles in one quarter.")
        prior = state["treaties"].get(body.previous)
        if body.previous and (not prior or cid not in prior["parties"] or prior["status"] != "proposed" or
                              set(prior["parties"]) != {cid, *body.partners}):
            raise Denied("This proposal cannot be countered.", 409)
        make_contract(state, cid, data, body.previous)
        if prior:
            prior["status"] = "countered"
    elif kind == "decision":
        t = state["treaties"].get(body.treaty)
        if not t or cid not in t["parties"]:
            raise Denied("Agreement not found.", 404)
        if body.decision == "cancel" and ((t["status"] == "proposed" and cid == t["proposer"]) or
            (t["status"] == "active" and t["termination"] == "Either party may give notice" and t["type"] != "Loan")):
            t["status"] = "cancelled"
        elif body.decision == "cancel" and t["status"] == "active" and t["type"] != "Loan":
            votes = t.setdefault("cancellation", [])
            if cid not in votes:
                votes.append(cid)
            if set(votes) == set(t["parties"]):
                t["status"] = "cancelled"
        elif t["status"] == "proposed" and cid != t["proposer"] and body.decision == "accept":
            accept(state, t, cid)
        elif t["status"] == "proposed" and cid != t["proposer"] and body.decision == "reject":
            t["status"] = "rejected"
        else:
            raise Denied("That action is unavailable for this agreement.", 409)
    elif kind == "message":
        parties = sorted({cid, *body.partners})
        if len(parties) != len(body.partners) + 1 or any(p not in state["world"] for p in parties):
            raise Denied("Choose valid, distinct private recipients.")
        state["messages"] = (state["messages"] + [{"id": secrets.token_hex(8), "parties": parties,
                             "thread": "-".join(parties), "sender": cid, "body": body.body, "turn": state["turn"]}])[-500:]
    elif kind == "resolution":
        if body.target not in state["world"]:
            raise Denied("Choose a participating country.")
        rid = f"A{state['turn']}-{len(state['resolutions']) + 1}"
        state["resolutions"][rid] = data | {"id": rid, "status": "open", "author": cid,
                                            "turn": state["turn"], "votes": {}, "debate": []}
    elif kind == "debate":
        item = state["resolutions"].get(body.resolution)
        if not item or item["status"] != "open":
            raise Denied("Debate has closed for this resolution.", 409)
        debate = item.setdefault("debate", [])
        if len(debate) >= 100:
            raise Denied("This resolution has reached its debate limit.", 409)
        debate.append({"author": cid, "body": body.body})
    elif kind == "vote":
        item = state["resolutions"].get(body.resolution)
        if not item or item["status"] != "open":
            raise Denied("This ballot is closed.", 409)
        item["votes"][cid] = body.position
    elif kind == "restrict":
        if cid == body.target or body.target not in state["world"]:
            raise Denied("Choose another country.")
        if any(r["source"] == cid and r["target"] == body.target and r["kind"] == body.kind for r in state["restrictions"]):
            raise Denied("This restriction already exists.")
        target = state["world"][body.target]
        state["restrictions"].append({"source": cid, "target": body.target, "kind": body.kind,
                                      "until": state["turn"] + body.duration - 1})
        target["tension"] = bounded(target["tension"] + (16 if body.kind == "embargo" else 10))
        c["tension"] = bounded(c["tension"] + 5)
        reminder(state, f"{kind}:{cid}:{body.target}:{state['turn']}", f"{c['name']} imposes {body.kind} on {target['name']}",
                 f"The measures are scheduled for {body.duration} quarters.")
    return False


PUBLIC = ("id", "map_id", "name", "capital", "position", "specialty", "gdp", "growth", "population",
          "stability", "inflation", "unemployment", "debt", "approval", "influence", "reputation", "tension")


def view(row, actor):
    s = row["state"]
    player = s["players"][actor]
    cid = player["country"]
    c = s["world"].get(cid)
    visible = {k: v for k, v in s["resolutions"].items()}
    visible = [r | {"votes": r["votes"] if r["status"] != "open" else {cid: r["votes"][cid]} if cid in r["votes"] else {}}
               for r in visible.values()]
    public = [{field: country[field] for field in PUBLIC} |
              {"scores": scores(country), "controlled": any(p["country"] == country["id"] for p in s["players"].values())}
              for country in s["world"].values()]
    routes = [{"parties": t["parties"], "type": t["type"]} for t in s["treaties"].values()
              if t["status"] in ("active", "completed") and ("Trade" == t["type"] or t["status"] == "active")
              and s["turn"] - t["turn"] <= 8]
    return {key: s[key] for key in ("mode", "config", "status", "turn", "deadline", "prices", "changes", "events",
                                   "news", "winner", "restrictions")} | {
        "name": row["name"], "code": row["code"], "version": row["version"], "host": row["host"] == actor,
        "players": [p | {"me": uid == actor, "host": uid == row["host"]} for uid, p in s["players"].items()],
        "me": player, "countries": public, "nation": {k: v for k, v in c.items() if k != "ai"} if c else None,
        "committed": s["committed"], "queue": s["actions"].get(cid, {}), "routes": routes,
        "treaties": [t for t in s["treaties"].values() if cid in t["parties"]],
        "messages": [m for m in s["messages"] if cid in m["parties"]], "resolutions": visible,
        "history": s["history"][-40:],
    }


def catalog():
    return {"resources": {k: {"name": v[0], "base": v[1]} for k, v in RESOURCES.items()},
            "policies": {k: dict(zip(("name", "category", "cost", "duration", "requires", "effects", "groups", "benefit", "risk"), v))
                         for k, v in POLICIES.items()},
            "research": {k: dict(zip(("name", "cost", "duration", "skill", "requires", "effects"), v)) for k, v in TECH.items()},
            "treaties": TREATIES, "victory": VICTORY}
