"""Deterministic production, national accounts and domestic policy."""

from .catalog import CHAINS, GROUPS, POLICIES, RESOURCES, TECH
from .diplomacy import bounded, pay, record, reminder

BUDGETS = {"balanced": (0, 0), "stimulus": (.022, -.009), "austerity": (-.022, .01)}
INDEX_FIELDS = {"quality", "energy", "food", "research", "industry", "infrastructure",
                "influence", "stability", "approval", "defense", "inequality", "emissions", "tension"}


def apply_effects(country, effects):
    for metric, effect in effects.items():
        if metric.startswith("capacity:"):
            r = country["resources"][metric.split(":")[1]]
            r["capacity"] = bounded(r["capacity"] + effect, 0, 180)
        elif metric in INDEX_FIELDS:
            country[metric] = bounded(country[metric] + effect)
        elif metric in ("tax", "spending", "tariff"):
            country[metric] = round(min(.45, max(0, country[metric] + effect)), 5)
        else:
            bounds = {"population": (1, 500), "interest": (.5, 18), "inflation": (-2, 20)}
            country[metric] = bounded(country[metric] + effect, *bounds[metric])


def process_actions(state, c, actions):
    cid = c["id"]
    quarter = state["turn"]
    if actions.get("budget") in BUDGETS:
        c["budget"] = actions["budget"]
    for key, amount in actions.get("investments", {}).items():
        if pay(state, cid, "domestic suppliers", amount, f"investment:{key}"):
            c["resources"][key]["capacity"] = bounded(c["resources"][key]["capacity"] + amount * .53, 0, 180)
            c["accounts"]["investment_outlay"] += amount
            c["report"].append(f"{amount:g} credits invested in {RESOURCES[key][0]}.")
        else:
            c["report"].append(f"Investment in {RESOURCES[key][0]} was skipped because funds were insufficient.")
    policy = actions.get("policy")
    if policy in POLICIES and policy not in c["policies"]:
        label, _, cost, duration, prerequisite, *_ = POLICIES[policy]
        if c["research"] >= prerequisite and pay(state, cid, "public administration", cost, f"policy:{policy}"):
            c["policies"][policy] = {"end": quarter + duration - 1, "status": "implementing"}
            c["accounts"]["policy_outlay"] += cost
            c["report"].append(f"{label} entered implementation for {duration} quarters.")
        else:
            c["report"].append(f"{label} was skipped because prerequisites or funds were insufficient.")
    tech = actions.get("research")
    if tech in TECH and tech not in c["tech"] and tech not in c["projects"]:
        label, cost, duration, skill, prerequisite, _ = TECH[tech]
        if c["research"] >= skill and (not prerequisite or prerequisite in c["tech"]) and pay(state, cid, "research labs", cost, f"research:{tech}"):
            c["projects"][tech] = {"end": quarter + duration - 1, "status": "in progress"}
            c["accounts"]["investment_outlay"] += cost
            c["report"].append(f"{label} research began.")
        else:
            c["report"].append(f"{label} research was skipped because prerequisites or funds were insufficient.")
    for key, p in c["policies"].items():
        if p["status"] != "implementing" or p["end"] > quarter:
            continue
        label, _, _, _, _, effects, group_effects, long, _ = POLICIES[key]
        apply_effects(c, effects)
        for g, change in group_effects.items():
            name = GROUPS[g]
            c["groups"][name] = bounded(c["groups"][name] + change)
        p["status"] = "active"
        c["accounts"]["policy_pressure"] += sum(group_effects.values()) / len(GROUPS)
        c["report"].append(f"{label} took effect. {long}.")
    for key, p in c["projects"].items():
        if p["status"] == "in progress" and p["end"] <= quarter:
            if key not in c["tech"]:
                c["tech"].append(key)
                apply_effects(c, TECH[key][5])
            p["status"] = "complete"
            c["report"].append(f"Research complete: {TECH[key][0]}.")


def produce(state, c, disruptions):
    cid = c["id"]
    for key in RESOURCES:
        r = c["resources"][key]
        inputs = CHAINS.get(key, {})
        target = r["capacity"] * (.80 + c["industry"] / 380) * disruptions.get((cid, key), 1)
        if key == "chips":
            target *= .69 + c["research"] / 145
        output = round(min([target, *(c["resources"][k]["stock"] / amount for k, amount in inputs.items())]), 3)
        for k, rate in inputs.items():
            stock = c["resources"][k]
            used = min(stock["stock"], round(output * rate, 3))
            stock["stock"] = round(stock["stock"] - used, 3)
            stock["industrial_use"] += used
            record(state, k, cid, "industry:" + key, used, f"production:{key}")
        r["production"] = output
        r["stock"] = round(r["stock"] + output, 3)
        record(state, key, "domestic production", cid, output, "output")
        if target > 0 and output / target < .75:
            c["report"].append(f"Input shortages constrained {RESOURCES[key][0]} output to {output / target:.0%} of its target.")


def use_resources(state, c):
    cid = c["id"]
    for key in RESOURCES:
        r = c["resources"][key]
        growth_factor = max(.82, min(1.33, (c["gdp"] / c["initial_gdp"]) ** .34))
        r["demand"] = round(r["need"] * growth_factor, 3)
        used = min(r["stock"], r["demand"])
        r["stock"] = round(r["stock"] - used, 3)
        r["consumed"] = used
        r["shortage"] = bounded(100 * (1 - used / r["demand"]))
        record(state, key, cid, "domestic consumers", used, "demand")
        # Reserves above ten normal quarters enter documented storage attrition.
        lost = round(max(0, r["stock"] - r["need"] * 10) * .25, 3)
        r["stock"] = round(r["stock"] - lost, 3)
        record(state, key, cid, "storage attrition", lost, "spoilage")
    for key in sorted(c["resources"], key=lambda k: c["resources"][k]["shortage"], reverse=True)[:3]:
        if c["resources"][key]["shortage"] > 1:
            c["report"].append(f"{RESOURCES[key][0]} shortage: {c['resources'][key]['shortage']:.0f}% of domestic demand unmet.")


def price_market(state):
    for key, (_, baseline) in RESOURCES.items():
        rows = [c["resources"][key] for c in state["world"].values()]
        supply = sum(r["production"] + r["stock"] * .055 for r in rows)
        demand = sum(r["demand"] + r["industrial_use"] for r in rows)
        pressure = (demand - supply) / max(1, demand)
        old = state["prices"][key]
        price = bounded(old * .53 + baseline * max(.45, min(2.3, 1 + 1.55 * pressure)) * .47,
                        baseline * .35, baseline * 3)
        state["prices"][key] = price
        state["changes"][key] = round(100 * (price - old) / old, 2)


def accounts(state, c, credit_stress=0):
    cid = c["id"]
    prior = c["gdp"]
    r = c["resources"]
    energy_shortage = (r["oil"]["shortage"] + 2 * r["electricity"]["shortage"] + r["gas"]["shortage"]) / 400
    food_shortage = (r["food"]["shortage"] + r["water"]["shortage"]) / 200
    industry_shortage = (r["steel"]["shortage"] + r["chips"]["shortage"] + r["machinery"]["shortage"]) / 300
    prior_supply = c.get("supply_stress", 0)
    stress = bounded(prior_supply * .52 + energy_shortage * .26 + food_shortage * .12 + industry_shortage * .18, 0, 1)
    c["supply_stress"] = stress
    gov, tax = BUDGETS[c["budget"]]
    spending_ratio = c["spending"] + gov
    growth_base = c["initial_gdp"] * (1 + min(.40, (state["turn"] - 1) * .006))
    productive_base = prior * .76 + growth_base * .24
    investment_outlay = c["accounts"]["investment_outlay"]
    policy_outlay = c["accounts"]["policy_outlay"]
    consumption = productive_base * (.63 - .055 * stress - .001 * (c["unemployment"] - 5) - .18 * tax)
    investment = productive_base * (.149 + c["industry"] / 5200 - .086 * stress - .0017 * (c["interest"] - 3) - .15 * (c["tax"] - .23) - .069 * credit_stress) + investment_outlay
    ordinary = round(productive_base * spending_ratio, 3)
    public = ordinary + policy_outlay
    nx = c["exports_value"] - c["imports_value"]
    c["gdp"] = round(sum(round(v, 3) for v in (consumption, investment, public, nx)), 3)
    c["growth"] = round(100 * (c["gdp"] / prior - 1), 2)
    revenue = round(c["gdp"] * (c["tax"] + tax) * (.94 - stress * .12), 3)
    interest = round(c["debt"] * c["interest"] * (1 + credit_stress) / 400, 3)
    balance = round(revenue - public - interest, 3)
    pay(state, "domestic taxpayers", cid, revenue, "tax revenue")
    borrowing = max(0, round(ordinary + interest - c["treasury"], 3))
    if c["treasury"] - ordinary - interest < 4 and c["debt"] < c["gdp"] * 2:
        borrowing = max(borrowing, min(16, round(c["gdp"] * .02, 3)))
    pay(state, "creditors", cid, borrowing, "bond issuance")
    c["debt"] = round(c["debt"] + borrowing, 3)
    pay(state, cid, "public services", ordinary, "public expenditure")
    pay(state, cid, "creditors", interest, "interest payments")
    if c["treasury"] > c["gdp"] * .30:
        repaid = round(min(c["debt"], c["treasury"] - c["gdp"] * .30), 3)
        pay(state, cid, "creditors", repaid, "debt repayment")
        c["debt"] = round(c["debt"] - repaid, 3)
    c["inflation"] = bounded(c["inflation"] * .68 + .68 + stress * 4 + max(-.7, min(1.5, state["changes"]["electricity"] * .052)) + gov * 9, -2, 18)
    c["unemployment"] = bounded(c["unemployment"] * .79 + 1.18 - c["growth"] * .19 + industry_shortage * 2.2 - gov * 17, 2, 28)
    c["currency"] = bounded(c["currency"] * .89 + 11 - (c["inflation"] - 2) * .26 + c["growth"] * .19, 45, 155)
    c["energy"] = bounded(c["energy"] + (.27 - energy_shortage) * 3 - .51)
    c["food"] = bounded(c["food"] + (.23 - food_shortage) * 3 - .46)
    c["accounts"].update({"consumption": round(consumption, 3), "investment": round(investment, 3),
                          "government": round(public, 3), "net_exports": round(nx, 3),
                          "revenue": revenue, "expenditure": round(public, 3), "interest": interest,
                          "balance": balance, "borrowing": borrowing, "productivity": round(1 - stress, 3)})
    c["report"].append(f"GDP moved {c['growth']:+.2f}%. Budget balance was {balance:+.2f} credits.")
    if stress > .06:
        c["report"].append(f"Supply-chain stress lowered business productivity by {stress:.0%}.")


def politics(state, c):
    stress = c["supply_stress"]
    for group, satisfaction in c["groups"].items():
        bias = c["growth"] * (.45 if group in ("Business owners", "Industrial organizations") else .18)
        shift = bias - stress * 3 - (c["inflation"] - 2.5) * (.20 if group == "Pensioners" else .10)
        c["groups"][group] = bounded(satisfaction * .94 + 67 * .06 + shift)
    mean = sum(c["groups"].values()) / len(GROUPS)
    c["approval"] = bounded(c["approval"] * .64 + mean * .36 + c["accounts"]["policy_pressure"] - stress * 4)
    c["protest"] = bounded(c["protest"] * .64 + max(0, 61 - c["approval"]) * .61 + stress * 6)
    c["stability"] = bounded(c["stability"] * .92 + 77 * .08 - c["protest"] * .15)
    c["trust"] = bounded(c["trust"] * .91 + c["approval"] * .09 - c["protest"] * .06)
    c["capital_points"] = bounded(c["capital_points"] + (c["approval"] - 58) * .1 - c["protest"] * .12)
    if c["protest"] >= 16:
        c["report"].append("Organized protests are reducing stability and political capital.")
    if state["config"]["elections"] and state["turn"] % 8 == 0:
        if c["approval"] < 58:
            c["budget"] = "balanced"
            c["capital_points"] = 32
            c["report"].append("The election replaced the governing coalition. The new cabinet adopted a balanced budget.")
            reminder(state, f"election:{c['id']}:{state['turn']}", f"Government changes in {c['name']}",
                     "A new coalition took office after the quarterly election.", "Domestic")
        else:
            c["capital_points"] = bounded(c["capital_points"] + 8)
            c["report"].append("The governing coalition secured another term.")
