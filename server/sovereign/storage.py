"""PostgreSQL persistence. Every mutation holds a per-room database row lock."""
import hashlib
import json
import os
from pathlib import Path

from psycopg import sql
from psycopg.rows import dict_row
from psycopg.types.json import Json, Jsonb
from psycopg_pool import AsyncConnectionPool

from .catalog import CHAINS, POLICIES, RESOURCES


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


class Store:
    def __init__(self):
        conninfo = os.environ.get("DATABASE_URL") or ("" if os.getenv("PGHOST") else "postgresql://sovereign:sovereign@127.0.0.1:5432/sovereign")
        connection_options = {"row_factory": dict_row}
        if os.getenv("DATABASE_DISABLE_PREPARE") == "1":
            connection_options["prepare_threshold"] = None
        self.pool = AsyncConnectionPool(conninfo,
                                        min_size=1, max_size=int(os.getenv("DATABASE_POOL", "12")),
                                        open=False, kwargs=connection_options)

    async def initialize(self):
        await self.pool.open(wait=True, timeout=15)
        async with self.pool.connection() as conn:
            await conn.execute("SELECT pg_advisory_xact_lock(678619420)")
            await conn.execute("CREATE TABLE IF NOT EXISTS migrations(name text PRIMARY KEY)")
            done = {row["name"] async for row in await conn.execute("SELECT name FROM migrations")}
            for path in sorted((Path(__file__).resolve().parents[1] / "migrations").glob("*.sql")):
                if path.name not in done:
                    await conn.execute(path.read_text(), prepare=False)
                    await conn.execute("INSERT INTO migrations(name) VALUES (%s)", (path.name,))
            await many(conn, "INSERT INTO resources VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
                       [(k, name, price) for k, (name, price) in RESOURCES.items()])
            await many(conn, "INSERT INTO production_chains VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
                       [(out, item, ratio) for out, inputs in CHAINS.items() for item, ratio in inputs.items()])
            await many(conn, "INSERT INTO laws VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                       [(k, v[0], v[1], Jsonb(v[2:])) for k, v in POLICIES.items()])

    async def user(self, token):
        if not token or len(token) > 100:
            return None
        async with self.pool.connection() as conn:
            return await (await conn.execute("SELECT id,name FROM users WHERE token_hash=%s AND expires_at>now()", (token_hash(token),))).fetchone()

    async def read(self, code, actor):
        async with self.pool.connection() as conn:
            return await (await conn.execute(
                "SELECT r.* FROM game_rooms r JOIN game_players p ON p.room=r.code WHERE r.code=%s AND p.user_id=%s",
                (code, actor))).fetchone()

    async def games(self, actor):
        async with self.pool.connection() as conn:
            return await (await conn.execute(
                "SELECT r.code,r.name,r.status,r.turn FROM game_rooms r JOIN game_players p ON p.room=r.code "
                "WHERE p.user_id=%s ORDER BY r.updated_at DESC LIMIT 30", (actor,))).fetchall()

    async def due(self, now):
        async with self.pool.connection() as conn:
            return await (await conn.execute(
                "SELECT code,turn FROM game_rooms WHERE status='active' AND deadline<=%s LIMIT 20", (now,))).fetchall()


async def many(conn, statement, rows):
    if rows:
        async with conn.cursor() as cur:
            await cur.executemany(statement, rows)


async def project(conn, table, rows, keys, updates=()):
    if not rows:
        return
    action = sql.SQL("DO NOTHING")
    if updates:
        fields = [sql.SQL("{0}=excluded.{0}").format(sql.Identifier(f)) for f in updates]
        action = sql.SQL("DO UPDATE SET ") + sql.SQL(",").join(fields)
    statement = sql.SQL("INSERT INTO {} VALUES ({}) ON CONFLICT ({}) {}").format(
        sql.Identifier(table), sql.SQL(",").join(sql.Placeholder() for _ in rows[0]),
        sql.SQL(",").join(map(sql.Identifier, keys)), action)
    await many(conn, statement, rows)


async def write_public_records(conn, code, state, before):
    treaties = [t for k, t in state["treaties"].items() if t != before["treaties"].get(k)]
    await project(conn, "treaties", [(code, t["id"], t["proposer"], t["status"], Jsonb(t)) for t in treaties],
                  ("room", "id"), ("status", "terms"))
    obligations = []
    for t in treaties:
        if t["resource"]:
            obligations.append((code, t["id"], 1, t["seller"], t["buyer"], t["resource"], t["quantity"]))
        if t["payment"]:
            origin, other = t["proposer"], t["parties"][1]
            source, target = ((t["buyer"], t["seller"]) if t["resource"] else
                              (other, origin) if t["type"] == "Technology license" else (origin, other))
            obligations.append((code, t["id"], 2, source, target, "credits", t["payment"]))
            if t["type"] == "Loan":
                obligations.append((code, t["id"], 3, target, source, "credits", round(t["payment"] * 1.08 / (t["duration"] - 1), 3)))
    await project(conn, "treaty_obligations", obligations, ("room", "treaty", "sequence"))
    messages = [m for m in state["messages"] if m["id"] not in before["messages"]]
    await project(conn, "negotiations", [(code, m["thread"], Jsonb(m["parties"])) for m in messages], ("room", "id"))
    await project(conn, "messages", [(code, m["id"], m["thread"], m["sender"], m["turn"], m["body"])
                                      for m in messages], ("room", "id"))
    resolutions = [r for k, r in state["resolutions"].items() if r != before["resolutions"].get(k)]
    await project(conn, "assembly_resolutions", [(code, r["id"], r["author"], Jsonb(r)) for r in resolutions],
                  ("room", "id"), ("data",))
    await project(conn, "votes", [(code, r["id"], cid, vote) for r in resolutions for cid, vote in r["votes"].items()],
                  ("room", "resolution", "country"), ("position",))


async def record_turn(conn, code, state, turn, actions):
    world = state["world"]
    await project(conn, "turn_snapshots", [(code, turn, Jsonb(state | {"history": state["history"][-1:], "ledger": []}))], ("room", "turn"))
    await project(conn, "turn_actions", [(code, turn, cid, Jsonb(a)) for cid, a in actions.items()], ("room", "turn", "country"))
    await project(conn, "country_state", [(code, cid, turn, Jsonb(c)) for cid, c in world.items()], ("room", "country", "turn"))
    await project(conn, "economic_indicators", [(code, cid, turn, c["gdp"], c["inflation"], c["unemployment"], c["debt"], c["approval"])
                                                 for cid, c in world.items()], ("room", "country", "turn"))
    await project(conn, "resource_inventories", [(code, cid, turn, key, r["stock"], r["production"], r["consumed"], r["imports"],
                                                 r["exports"], r["capacity"], r["shortage"])
                                                 for cid, c in world.items() for key, r in c["resources"].items()],
                  ("room", "country", "turn", "resource"))
    await project(conn, "population_groups", [(code, cid, turn, key, value) for cid, c in world.items()
                                                for key, value in c["groups"].items()], ("room", "country", "turn", "name"))
    await project(conn, "policy_actions", [(code, cid, key, p["end"], p["status"]) for cid, c in world.items()
                                             for key, p in c["policies"].items()], ("room", "country", "law"), ("status",))
    await project(conn, "research_projects", [(code, cid, key, p["end"], p["status"]) for cid, c in world.items()
                                                for key, p in c["projects"].items()], ("room", "country", "technology"), ("status",))
    await project(conn, "diplomatic_relations", [(code, cid, key, val) for cid, c in world.items()
                                                   for key, val in c["ai"]["relationships"].items()],
                  ("room", "country", "partner"), ("standing",))
    await project(conn, "ai_state", [(code, cid, Jsonb(c["ai"])) for cid, c in world.items()], ("room", "country"), ("memory",))
    await project(conn, "world_events", [(code, e["id"], turn, Jsonb(e)) for e in state["events"] if e["turn"] == turn], ("room", "id"))
    await project(conn, "news_articles", [(code, f"{turn}:{i}", turn, n["ref"], Jsonb(n))
                                            for i, n in enumerate(n for n in state["news"] if n["turn"] == turn)], ("room", "id"))
    await project(conn, "market_prices", [(code, turn, key, price) for key, price in state["prices"].items()], ("room", "turn", "resource"))
    await project(conn, "postings", [(code, turn, i, p["from"], p["to"], p["unit"], p["amount"], p["ref"])
                                      for i, p in enumerate(state["ledger"])], ("room", "turn", "sequence"))


def capture(state):
    return {"treaties": json.loads(json.dumps(state["treaties"])), "messages": {m["id"] for m in state["messages"]},
            "resolutions": json.loads(json.dumps(state["resolutions"]))}
