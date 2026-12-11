"""Contract settlement and NPC diplomacy. Country identifiers are stable within a room."""

from .catalog import RESOURCES, TREATIES


def bounded(value, low=0, high=100):
    return round(max(low, min(high, value)), 3)


def record(state, unit, source, target, amount, ref):
    if amount > 0:
        state["ledger"].append({"unit": unit, "from": source, "to": target,
                                "amount": round(amount, 3), "ref": ref, "turn": state["turn"]})


def pay(state, source, target, amount, ref):
    if source == target or amount < 0:
        return False
    world = state["world"]
    if source in world and world[source]["treasury"] + 1e-7 < amount:
        return False
    if source in world:
        world[source]["treasury"] = round(max(0, world[source]["treasury"] - amount), 3)
    if target in world:
        world[target]["treasury"] = round(world[target]["treasury"] + amount, 3)
    record(state, "credits", source, target, amount, ref)
    return True


def reminder(state, ref, title, body, category="Diplomacy"):
    state["news"].append({"title": title, "body": body, "category": category,
                          "turn": state["turn"], "ref": ref})


def make_contract(state, origin, details, previous=None):
    parties = [origin, *details["partners"]]
    if len(set(parties)) != len(parties) or any(p not in state["world"] for p in parties):
        raise ValueError("Choose distinct, participating nations.")
    if details["type"] not in TREATIES:
        raise ValueError("Unknown treaty type.")
    if details["type"] in ("Trade", "Loan", "Financial aid", "Investment", "Technology license") and len(parties) != 2:
        raise ValueError("This agreement requires exactly two parties.")
    if details["type"] == "Trade" and not details["resource"]:
        raise ValueError("A trade treaty requires a resource and a positive quantity.")
    if details["type"] != "Trade" and details["resource"]:
        raise ValueError("Resource shipments use the Trade treaty type.")
    if details["resource"] and (details["resource"] not in RESOURCES or details["quantity"] <= 0):
        raise ValueError("Choose a known resource and a positive quantity.")
    if details["type"] in ("Loan", "Financial aid", "Investment", "Technology license") and details["payment"] <= 0:
        raise ValueError("Set a positive payment for this treaty.")
    if details["type"] == "Technology license" and details["technology"] not in state["world"][origin]["tech"]:
        raise ValueError("A technology license requires a technology completed by the proposer.")
    key = f"T{state['turn']}-{len(state['treaties']) + 1}"
    seller, buyer = origin, parties[1]
    if details["direction"] == "buy":
        seller, buyer = buyer, seller
    t = {**details, "id": key, "proposer": origin, "parties": parties, "seller": seller,
         "buyer": buyer, "status": "proposed", "accepted": [origin], "turn": state["turn"],
         "remaining": details["duration"], "executions": 0, "previous": previous}
    state["treaties"][key] = t
    return t


def accept(state, treaty, country):
    if country not in treaty["parties"]:
        raise ValueError("This negotiation is private.")
    if country not in treaty["accepted"]:
        treaty["accepted"].append(country)
    if set(treaty["accepted"]) == set(treaty["parties"]):
        treaty["status"] = "active"
        names = " and ".join(state["world"][p]["name"] for p in treaty["parties"])
        reminder(state, treaty["id"], f"{names} sign a {treaty['type'].lower()} agreement",
                 f"The agreement has a term of {treaty['duration']} quarters.")


def nominate_npc_actions(state, rng, humans):
    world = state["world"]
    for cid, c in world.items():
        if cid in humans:
            continue
        queue = state["actions"].setdefault(cid, {"investments": {}})
        if c["treasury"] > 30 and rng.random() < .29:
            resource = max(c["resources"], key=lambda k: c["resources"][k]["need"] - c["resources"][k]["production"])
            queue["investments"][resource] = round(min(c["treasury"] * .17, 15), 1)
        if c["treasury"] > 38 and rng.random() < .22:
            queue["policy"] = "clean_grid" if c["ai"]["goal"] == "resilience" else "innovation"
        if c["treasury"] > 50 and rng.random() < .18:
            focus = {"resilience": "renewables", "innovation": "digital", "security": "agriculture"}
            queue["research"] = focus.get(c["ai"]["goal"], "manufacturing")
        if c["inflation"] > 7:
            queue["budget"] = "austerity"
        elif c["unemployment"] > 9:
            queue["budget"] = "stimulus"

    for treaty in list(state["treaties"].values()):
        if treaty["status"] != "proposed":
            continue
        for cid in treaty["parties"]:
            if cid in treaty["accepted"] or cid in humans:
                continue
            c = world[cid]
            partner = treaty["proposer"]
            score = (world[partner]["reputation"] - 50) * .009 + c["ai"]["risk"] * .4
            if treaty["resource"]:
                inventory = c["resources"][treaty["resource"]]
                quote = treaty["payment"] / max(.01, treaty["quantity"])
                fair = state["prices"][treaty["resource"]] / 100
                if cid == treaty["seller"]:
                    score += min(1, max(-2, quote / fair - 1)) + min(.55, (inventory["stock"] / inventory["need"] - 1) / 2)
                    if inventory["stock"] < treaty["quantity"] + inventory["need"] * .45:
                        score -= 1.5
                else:
                    score += min(1, max(-2, 1 - quote / fair)) + max(-.2, 1 - inventory["stock"] / (inventory["need"] * 2))
                    if c["treasury"] < treaty["payment"]:
                        score -= 2
            elif treaty["type"] in ("Financial aid", "Investment", "Loan") and treaty["proposer"] == cid:
                score -= .4
            if score >= .07:
                accept(state, treaty, cid)
                decision = "accepted"
            else:
                treaty["status"] = "rejected"
                decision = "declined"
            c["ai"]["memory"] = (c["ai"]["memory"] + [{"id": treaty["id"], "partner": partner,
                                                       "decision": decision, "turn": state["turn"]}])[-30:]
            if decision == "declined":
                break

    for order, buyer_id in enumerate([*sorted(humans), *sorted(world)]):
        buyer = world[buyer_id]
        if rng.random() >= (.90 if order < len(humans) and state["turn"] <= 2 else .13):
            continue
        key = min(buyer["resources"], key=lambda k: buyer["resources"][k]["production"] / buyer["resources"][k]["need"])
        sellers = [x for x in world.values() if x["id"] not in humans and x["id"] != buyer_id and
                   x["resources"][key]["stock"] > x["resources"][key]["need"] * 1.6]
        if not sellers or any(t["buyer"] == buyer_id and t["resource"] == key and t["status"] in ("proposed", "active")
                              for t in state["treaties"].values()):
            continue
        seller = max(sellers, key=lambda x: x["resources"][key]["stock"] / x["resources"][key]["need"])
        quantity = round(min(13, buyer["resources"][key]["need"] * .65), 1)
        terms = {"partners": [buyer_id], "type": "Trade", "resource": key, "quantity": quantity,
                 "direction": "sell", "payment": round(quantity * state["prices"][key] * .011, 2),
                 "duration": 3, "termination": "Either party may give notice", "penalty": 2,
                 "technology": None, "note": "Quarterly supply at a fixed price."}
        t = make_contract(state, seller["id"], terms)
        if buyer_id not in humans and buyer["treasury"] > terms["payment"] * 3:
            accept(state, t, buyer_id)

    if state["turn"] % 4 == 0:
        npcs = sorted(set(world) - humans)
        if len(npcs) >= 2:
            proposer, partner = rng.sample(npcs, 2)
            terms = {"partners": [partner], "type": "Economic alliance", "resource": None,
                     "quantity": 0, "direction": "sell", "payment": 0, "duration": 4,
                     "termination": "Either party may give notice", "penalty": 0,
                     "technology": None, "note": "Coordinate investment and regional trade."}
            accept(state, make_contract(state, proposer, terms), partner)


def breach(state, treaty, offender, beneficiary, reason):
    treaty["status"] = "breached"
    world = state["world"]
    world[offender]["reputation"] = bounded(world[offender]["reputation"] - 8)
    world[offender]["tension"] = bounded(world[offender]["tension"] + 5)
    world[offender]["ai"]["relationships"][beneficiary] = bounded(
        world[offender]["ai"]["relationships"].get(beneficiary, 50) - 10)
    world[beneficiary]["ai"]["relationships"][offender] = bounded(
        world[beneficiary]["ai"]["relationships"].get(offender, 50) - 12)
    pay(state, offender, beneficiary, min(world[offender]["treasury"], treaty["penalty"]), treaty["id"] + ":penalty")
    world[offender]["report"].append(f"{treaty['id']} breached: {reason}. Credibility fell by 8 points.")
    world[beneficiary]["report"].append(f"{treaty['id']} ended after a counterparty breach: {reason}.")
    reminder(state, treaty["id"], f"International agreement ends in breach", "A scheduled obligation could not be settled.")


def settle_contracts(state):
    world = state["world"]
    blocked = {(r["source"], r["target"]) for r in state["restrictions"]
               if r["until"] >= state["turn"] and r["kind"] == "embargo"}
    sanctioned = {(r["source"], r["target"]) for r in state["restrictions"]
                  if r["until"] >= state["turn"] and r["kind"] == "sanctions"}
    trade_pairs = {frozenset(t["parties"]) for t in state["treaties"].values()
                   if t["status"] == "active" and t["type"] == "Free trade"}
    for t in state["treaties"].values():
        if t["status"] != "active":
            continue
        sid, bid = t["seller"], t["buyer"]
        seller, buyer, key, price = world[sid], world[bid], t["resource"], t["payment"]
        if key:
            sr, br = seller["resources"][key], buyer["resources"][key]
            blocked_route = (sid, bid) in blocked or (bid, sid) in blocked
            if blocked_route or sr["stock"] + 1e-7 < t["quantity"]:
                breach(state, t, sid, bid, "route embargoed" if blocked_route else "insufficient export reserves")
                continue
            tariff = 0 if frozenset((sid, bid)) in trade_pairs else buyer["tariff"]
            sanction = .16 if (bid, sid) in sanctioned or (sid, bid) in sanctioned else 0
            fee = round(price * (tariff + sanction), 3)
            if buyer["treasury"] + 1e-7 < price + fee:
                breach(state, t, bid, sid, "insufficient payment funds")
                continue
            pay(state, bid, sid, price, t["id"])
            pay(state, bid, "customs", fee, t["id"] + ":tariff")
            seller["exports_value"] += price
            buyer["imports_value"] += price + fee
            sr["stock"] = round(max(0, sr["stock"] - t["quantity"]), 3)
            br["stock"] = round(br["stock"] + t["quantity"], 3)
            sr["exports"] += t["quantity"]
            br["imports"] += t["quantity"]
            record(state, key, sid, bid, t["quantity"], t["id"])
            statement = f"{t['quantity']:g} units of {RESOURCES[key][0]} shipped from {seller['name']} to {buyer['name']} for {price:g} credits."
            seller["report"].append(statement)
            buyer["report"].append(statement)
        elif t["type"] in ("Financial aid", "Investment", "Loan", "Technology license"):
            proposer, other = t["proposer"], next(p for p in t["parties"] if p != t["proposer"])
            source, target, amount = proposer, other, price
            if t["type"] == "Technology license":
                source, target = other, proposer
            if t["type"] == "Loan" and t["executions"]:
                source, target, amount = other, proposer, round(price * 1.08 / (t["duration"] - 1), 3)
            if not pay(state, source, target, amount, t["id"]):
                breach(state, t, source, target, "unfunded financial obligation")
                continue
            if t["type"] == "Investment":
                world[other]["industry"] = bounded(world[other]["industry"] + min(3, price / 15))
            if t["type"] == "Technology license" and t["technology"] not in world[other]["tech"]:
                from .economy import apply_effects
                from .catalog import TECH
                world[other]["tech"].append(t["technology"])
                apply_effects(world[other], TECH[t["technology"]][5])
        else:
            for cid in t["parties"]:
                c = world[cid]
                if t["type"] == "Research partnership":
                    c["research"] = bounded(c["research"] + 1.6)
                elif t["type"] == "Collective defense":
                    c["defense"] = bounded(c["defense"] + 1.1)
                elif t["type"] in ("Ceasefire", "Peace agreement", "Non-aggression"):
                    c["tension"] = bounded(c["tension"] - 7)
                else:
                    c["influence"] = bounded(c["influence"] + .7)
        t["executions"] += 1
        t["remaining"] -= 1
        t["status"] = "completed" if not t["remaining"] else "active"
        for cid in t["parties"]:
            c = world[cid]
            c["reputation"] = bounded(c["reputation"] + .25)
            for partner in set(t["parties"]) - {cid}:
                c["ai"]["relationships"][partner] = bounded(c["ai"]["relationships"].get(partner, 50) + .6)
    state["restrictions"] = [r for r in state["restrictions"] if r["until"] >= state["turn"]]


def respond_to_messages(state, humans):
    """One NPC dispatch per active thread and quarter. No private figures are quoted."""
    latest_by_thread = {m["thread"]: m for m in state["messages"]
                        if m["turn"] == state["turn"] and m["sender"] in humans}
    messages = []
    for thread, original in latest_by_thread.items():
        author = original["sender"]
        for cid in sorted(set(original["parties"]) - humans):
            country = state["world"][cid]
            strained = country["ai"]["relationships"].get(author, 50) < 36
            restricted = any(r["target"] == cid and r["source"] == author for r in state["restrictions"])
            if restricted:
                reply = "Our delegation requests a review of the existing trade measures before opening new talks."
            elif strained:
                reply = "We can reopen talks if the new terms include enforceable commitments and a review clause."
            elif country["ai"]["goal"] == "innovation":
                reply = "Our delegation is open to a research partnership or a priced supply offer with clear milestones."
            else:
                reply = "We can review a structured offer. Please include quantities, term length and settlement conditions."
            messages.append({"id": f"npc:{original['id']}:{cid}", "thread": thread,
                             "parties": original["parties"], "sender": cid, "turn": state["turn"], "body": reply})
            country["ai"]["memory"] = (country["ai"]["memory"] + [
                {"partner": author, "decision": "responded", "message": original["id"], "turn": state["turn"]}])[-30:]
    state["messages"] = (state["messages"] + messages)[-500:]
