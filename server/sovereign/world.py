import random

from .catalog import EARTH, FICTION, GROUPS, RESOURCES


def build_world(seed, mode):
    rng = random.Random(seed)
    world = {}
    for i, (fictional, capital, lon, lat, scale, specialty) in enumerate(FICTION):
        code = "N%02d" % (i + 1)
        map_id = code
        if mode == "earth":
            fictional, capital, lon, lat, map_id = EARTH[i]
        gdp = round(135 + scale * 444 + rng.uniform(-18, 18), 2)
        population = round(scale * rng.uniform(25, 42), 1)
        c = {
            "id": code, "map_id": map_id, "name": fictional, "capital": capital,
            "position": [lon, lat], "specialty": list(specialty), "population": population,
            "gdp": gdp, "initial_gdp": gdp, "growth": round(rng.uniform(0.6, 2.9), 2),
            "treasury": round(gdp * rng.uniform(.08, .13), 2),
            "debt": round(gdp * rng.uniform(.35, .78), 2),
            "inflation": round(rng.uniform(2.1, 4.9), 2), "unemployment": round(rng.uniform(4, 8), 2),
            "stability": rng.randint(62, 83), "approval": rng.randint(59, 77),
            "industry": rng.randint(43, 73), "infrastructure": rng.randint(45, 76),
            "research": rng.randint(41, 72), "energy": rng.randint(48, 78),
            "food": rng.randint(51, 81), "influence": rng.randint(34, 70),
            "defense": rng.randint(32, 72), "inequality": rng.randint(28, 51),
            "quality": rng.randint(55, 77), "trust": rng.randint(60, 75),
            "protest": 3, "capital_points": 50, "emissions": rng.randint(39, 70),
            "interest": 3.5, "currency": 100, "reputation": 70, "tension": 10,
            "tax": .23, "spending": .207, "tariff": 0, "budget": "balanced",
            "resources": {}, "groups": {g: rng.randint(55, 78) for g in GROUPS},
            "policies": {}, "tech": [], "projects": {}, "report": [], "accounts": {},
            "ai": {"goal": rng.choice(["security", "prosperity", "innovation", "resilience"]),
                   "risk": rng.uniform(.35, .83), "constraints": "Preserve strategic reserves and fiscal capacity",
                   "priorities": list(specialty), "memory": [], "relationships": {}},
        }
        for n, resource in enumerate(RESOURCES):
            need = (11 + scale * 8) * (1.28 if n < 6 else .70) * rng.uniform(.78, 1.13)
            factor = rng.uniform(.62, 1.23)
            if resource in specialty:
                factor = rng.uniform(1.55, 2.10)
            if resource == "oil" and i == 0:
                factor = .32
            c["resources"][resource] = {"stock": round(need * (1.45 if i == 0 and resource == "oil" else rng.uniform(2.2, 4.7)), 3),
                                       "capacity": round(need * factor, 3),
                                       "production": round(need * factor * .93, 3), "need": round(need, 3),
                                       "consumed": round(need, 3), "imports": 0, "exports": 0,
                                       "shortage": 0, "industrial_use": 0}
        world[code] = c
    return world


def initial_state(seed, mode, config):
    world = build_world(seed, mode)
    return {
        "seed": seed, "mode": mode, "config": config, "status": "lobby", "turn": 1,
        "deadline": None, "world": world, "players": {}, "committed": {}, "actions": {},
        "treaties": {}, "messages": [], "events": [], "resolutions": {}, "restrictions": [],
        "ledger": [], "history": [], "news": [
            {"title": "Global commodity markets open for the first quarter",
             "body": f"{len(world)} economies enter the opening quarter with independent production and reserves.",
             "category": "Markets", "turn": 1, "ref": "world-seed"}
        ], "prices": {k: v[1] for k, v in RESOURCES.items()}, "changes": {}, "winner": [],
    }
