"""HTTP commands and opaque WebSocket invalidation notices."""
import asyncio
import contextlib
import json
import logging
import os
import re
import secrets
import time
from contextlib import asynccontextmanager

from fastapi import Body, Depends, FastAPI, HTTPException, Request, Response, WebSocket
from psycopg.types.json import Json, Jsonb
from pydantic import Field
from redis.asyncio import Redis
from redis.exceptions import RedisError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .ai import Advisory, DiplomaticReply, Editorial, Legislation, OpenAIProvider, local_advice, local_draft
from .engine import resolve, set_deadline
from .game import Config, Denied, Model, catalog, command, opening_proposals, validate_command, view
from .storage import Store, capture, many, record_turn, token_hash, write_public_records
from .world import initial_state

log = logging.getLogger("sovereign")
COOKIE = "sovereign_session"
CODE = re.compile(r"^[A-Z2-9]{6}$")
ID_KEY = re.compile(r"^[a-zA-Z0-9_-]{10,100}$")
EVENTS = {"ready": "player_ready", "start": "turn_started", "commit": "turn_committed",
          "message": "message_received", "treaty": "trade_proposal_received", "decision": "treaty_updated"}
EDITOR_QUEUE = "editorial:quarter"
LIMIT = """local n = redis.call('INCR', KEYS[1]); if n == 1 then redis.call('EXPIRE',KEYS[1],ARGV[1]) end; return n"""
provider = OpenAIProvider()


class Identity(Model):
    name: str = Field(min_length=2, max_length=40)


class Create(Model):
    name: str = Field(min_length=3, max_length=50)
    config: Config = Field(default_factory=Config)
    seed: int | None = Field(None, ge=0, le=2147483647)


class Join(Model):
    spectator: bool = False


class Question(Model):
    prompt: str = Field(min_length=2, max_length=600)


def same_origin(obj):
    origin = obj.headers.get("origin")
    if not origin:
        return True
    allowed = [entry.strip().rstrip("/") for entry in os.getenv("APP_ORIGINS", "").split(",") if entry.strip()]
    if allowed:
        return origin in allowed
    host = obj.headers.get("host", "")
    return origin in (f"http://{host}", f"https://{host}")


def code_value(raw):
    code = raw.upper()
    if not CODE.fullmatch(code):
        raise HTTPException(404, "Room not found or access unavailable.")
    return code


def public_room(row, actor):
    if not row:
        raise HTTPException(404, "Room not found or access unavailable.")
    return view(row, actor)


def player(name, spectator=False):
    return {"name": name, "country": None, "ready": False, "spectator": spectator}


async def publish(app, code, version, *events):
    with contextlib.suppress(RedisError):
        await app.state.redis.publish(f"room:{code}", ",".join((str(version), *events)))


async def announce(app, row, events):
    code, version = row["code"], row["version"]
    await publish(app, code, version, *events)
    if "turn_resolved" in events and os.getenv("OPENAI_API_KEY"):
        quarter = row["state"]["history"][-1]["turn"]
        with contextlib.suppress(RedisError):
            await app.state.redis.rpush(EDITOR_QUEUE, json.dumps([code, quarter]))


async def publish_private(app, row, countries, event):
    version = row["version"]
    with contextlib.suppress(RedisError):
        for uid, player in row["state"]["players"].items():
            if player["country"] in countries:
                await app.state.redis.publish(f"room:{row['code']}:{uid}", f"{version},{event}")


async def limit(app, key, maximum, seconds):
    try:
        count = await app.state.redis.eval(LIMIT, 1, key, seconds)
    except RedisError:
        log.warning("Redis unavailable while checking rate limit")
        if key.startswith(("ai:", "identity:", "create:")):
            raise HTTPException(503, "This action is temporarily unavailable.") from None
        return
    if count > maximum:
        raise HTTPException(429, "Too many requests. Wait before trying again.")


async def save(conn, row, state, actor, action):
    row["state"] = state
    row["version"] += 1
    await conn.execute("UPDATE game_rooms SET version=%s,status=%s,turn=%s,deadline=%s,state=%s,updated_at=now() WHERE code=%s",
                       (row["version"], state["status"], state["turn"], state["deadline"], Json(state), row["code"]))
    await conn.execute("INSERT INTO audit_logs(room,version,actor,action) VALUES (%s,%s,%s,%s)",
                       (row["code"], row["version"], actor, action))


async def advance(conn, row, actor, command_name, before):
    s = row["state"]
    turn = s["turn"]
    queued = s["actions"].copy()
    resolve(s)
    outcome = ["turn_resolved", "market_updated", "breaking_news"]
    if s["status"] == "active":
        outcome.append("turn_started")
    if s["events"] and s["events"][-1]["turn"] == turn:
        outcome.append("world_event_triggered")
    await write_public_records(conn, row["code"], s, before)
    await record_turn(conn, row["code"], s, turn, queued)
    await save(conn, row, s, actor, command_name)
    return outcome


async def editor_context(app, code, quarter):
    async with app.state.store.pool.connection() as conn:
        row = await (await conn.execute("SELECT state FROM game_rooms WHERE code=%s", (code,))).fetchone()
    if not row:
        return
    s = row["state"]
    news = next((n for n in reversed(s["news"]) if n["turn"] == quarter and n["ref"].startswith("market:")), None)
    event = next((e for e in s["events"] if e["turn"] == quarter), None)
    if not news or news.get("analysis"):
        return
    cap = int(os.getenv("AI_ROOM_BUDGET_PER_TURN", "4"))
    try:
        await limit(app, f"ai:room:{code}:{quarter}", cap, 86400)
    except HTTPException:
        return
    facts = {"market": news["title"], "basis": news["body"], "event": (
        {"title": event["title"], "cause": event["cause"], "turn": quarter + 1, "duration": event["duration"]}
        if event else None)}
    editorial = await provider.ask(
        "Write two short analytical sentences about the verified market move and one about the supplied event, if present. "
        "Use conditional language for interpretations. Supply an empty event_context when there is no event. "
        "Never introduce new places, people, figures, events or inferred causes.", facts, Editorial)
    if not editorial or not 0 < len(editorial.market_context.strip()) <= 430 or len(editorial.event_context) > 300:
        return
    async with app.state.store.pool.connection() as conn:
        row = await (await conn.execute("SELECT * FROM game_rooms WHERE code=%s FOR UPDATE", (code,))).fetchone()
        s = row["state"]
        article = next((n for n in s["news"] if n["ref"] == news["ref"]), None)
        if not article or article.get("analysis"):
            return
        article["analysis"] = editorial.market_context.strip()
        await conn.execute("UPDATE news_articles SET data=%s WHERE room=%s AND reference=%s",
                           (Jsonb(article), code, article["ref"]))
        for incident in s["events"]:
            if event and incident["id"] == event["id"] and editorial.event_context.strip():
                incident["context"] = editorial.event_context.strip()
                await conn.execute("UPDATE world_events SET data=%s WHERE room=%s AND id=%s",
                                   (Jsonb(incident), code, incident["id"]))
                break
        await save(conn, row, s, None, "editorial_context")
    await publish(app, code, row["version"], "breaking_news")


async def editor_worker(app):
    while True:
        try:
            item = await app.state.redis.blpop(EDITOR_QUEUE, timeout=2)
            if item:
                await editor_context(app, *json.loads(item[1]))
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Optional newsroom job failed")
            await asyncio.sleep(2)


async def timer(app):
    while True:
        try:
            for due in await app.state.store.due(time.time()):
                async with app.state.store.pool.connection() as conn:
                    row = await (await conn.execute("SELECT * FROM game_rooms WHERE code=%s FOR UPDATE SKIP LOCKED",
                                                   (due["code"],))).fetchone()
                    if not row:
                        continue
                    s = row["state"]
                    if s["status"] != "active" or s["turn"] != due["turn"] or not s["deadline"] or s["deadline"] > time.time():
                        continue
                    events = await advance(conn, row, None, "deadline", capture(s))
                await announce(app, row, events)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Timed resolution failed")
        await asyncio.sleep(1)


@asynccontextmanager
async def lifespan(app):
    app.state.store = Store()
    app.state.redis = Redis.from_url(os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0"), decode_responses=True,
                                    socket_connect_timeout=2, socket_timeout=3)
    await app.state.store.initialize()
    tasks = [asyncio.create_task(timer(app))]
    if os.getenv("OPENAI_API_KEY"):
        tasks.append(asyncio.create_task(editor_worker(app)))
    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        for task in tasks:
            with contextlib.suppress(asyncio.CancelledError):
                await task
        await app.state.redis.aclose()
        await app.state.store.pool.close()


app = FastAPI(title="Sovereign", version="1.0.0", lifespan=lifespan,
              docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json")
trusted = os.getenv("TRUSTED_HOSTS")
if trusted:
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[x.strip() for x in trusted.split(",")] + ["localhost"])


@app.middleware("http")
async def privacy(request, call_next):
    if request.method not in ("GET", "HEAD", "OPTIONS") and not same_origin(request):
        return Response(status_code=403)
    if request.method in ("POST", "PUT"):
        length = request.headers.get("content-length", "")
        if length.isdigit() and int(length) > 16384:
            return Response(status_code=413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


async def identity(request: Request):
    user = await request.app.state.store.user(request.cookies.get(COOKIE))
    if not user:
        raise HTTPException(401, "A player session is required.")
    return user


@app.get("/api/health")
async def health(request: Request):
    try:
        await request.app.state.redis.ping()
        async with request.app.state.store.pool.connection() as conn:
            await conn.execute("SELECT 1")
    except Exception as e:
        raise HTTPException(503, "Database or cache unavailable.") from e
    return {"status": "ok"}


@app.get("/api/catalog")
async def get_catalog():
    return catalog()


@app.get("/api/session")
async def session(user=Depends(identity)):
    return {"name": user["name"]}


@app.post("/api/session", status_code=201)
async def sign_in(body: Identity, req: Request, response: Response):
    addr = req.client.host if req.client else "local"
    await limit(req.app, "identity:" + addr, 25, 60)
    store = req.app.state.store
    existing = await store.user(req.cookies.get(COOKIE))
    async with store.pool.connection() as conn:
        if existing:
            await conn.execute("UPDATE users SET name=%s WHERE id=%s", (body.name, existing["id"]))
        else:
            token = secrets.token_urlsafe(32)
            await conn.execute("INSERT INTO users(id,name,token_hash) VALUES (%s,%s,%s)",
                               (secrets.token_hex(12), body.name, token_hash(token)))
            response.set_cookie(COOKIE, token, path="/", httponly=True, samesite="lax",
                                secure=os.getenv("COOKIE_SECURE") == "1", max_age=60 * 60 * 24 * 180)
    return {"name": body.name}


@app.get("/api/rooms")
async def saved(req: Request, user=Depends(identity)):
    return await req.app.state.store.games(user["id"])


@app.post("/api/rooms", status_code=201)
async def create(body: Create, req: Request, user=Depends(identity)):
    await limit(req.app, "create:" + user["id"], 8, 60)
    config = body.config.rules()
    s = initial_state(body.seed if body.seed is not None else secrets.randbelow(2147483647), config["mode"], config)
    me = player(user["name"])
    s["players"][user["id"]] = me
    if config["training"]:
        me.update(country="N01", ready=True)
        s["status"] = "active"
        set_deadline(s)
        opening_proposals(s)
    async with req.app.state.store.pool.connection() as conn:
        for _ in range(8):
            code = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(6))
            row = await (await conn.execute(
                "INSERT INTO game_rooms(code,name,host,status,turn,deadline,state) VALUES (%s,%s,%s,%s,1,%s,%s) "
                "ON CONFLICT DO NOTHING RETURNING *", (code, body.name, user["id"], s["status"], s["deadline"], Json(s)))).fetchone()
            if row:
                break
        else:
            raise HTTPException(503, "Room code generation failed. Try again.")
        await many(conn, "INSERT INTO countries VALUES (%s,%s,%s,%s,%s)",
                   [(code, k, v["name"], v["capital"], v["map_id"]) for k, v in s["world"].items()])
        await conn.execute("INSERT INTO game_players VALUES (%s,%s,%s,%s,%s)", (code, user["id"], me["country"], me["ready"], False))
        await conn.execute("INSERT INTO audit_logs(room,version,actor,action) VALUES (%s,1,%s,'create')", (code, user["id"]))
        await write_public_records(conn, code, s, {"treaties": {}, "messages": set(), "resolutions": {}})
    return view(row, user["id"])


@app.post("/api/rooms/{code}/join")
async def join(code: str, body: Join, req: Request, user=Depends(identity)):
    code = code_value(code)
    await limit(req.app, "join:" + user["id"], 18, 60)
    async with req.app.state.store.pool.connection() as conn:
        row = await (await conn.execute("SELECT * FROM game_rooms WHERE code=%s FOR UPDATE", (code,))).fetchone()
        if not row:
            raise HTTPException(404, "Room not found or access unavailable.")
        s = row["state"]
        if user["id"] in s["players"]:
            return view(row, user["id"])
        if s["config"]["training"] or (s["status"] != "lobby" and not body.spectator):
            raise HTTPException(409, "This game has started. Join as a spectator.")
        if not body.spectator and sum(not p["spectator"] for p in s["players"].values()) >= s["config"]["seats"]:
            raise HTTPException(409, "Every player seat is taken.")
        if len(s["players"]) >= 60:
            raise HTTPException(409, "This room is full.")
        s["players"][user["id"]] = player(user["name"], body.spectator)
        await conn.execute("INSERT INTO game_players VALUES (%s,%s,NULL,false,%s)", (code, user["id"], body.spectator))
        await save(conn, row, s, user["id"], "join")
    await publish(req.app, code, row["version"], "player_joined")
    return view(row, user["id"])


@app.get("/api/rooms/{code}")
async def state(code: str, req: Request, user=Depends(identity)):
    return public_room(await req.app.state.store.read(code_value(code), user["id"]), user["id"])


@app.get("/api/rooms/{code}/history")
async def history(code: str, req: Request, user=Depends(identity)):
    code = code_value(code)
    public_room(await req.app.state.store.read(code, user["id"]), user["id"])
    async with req.app.state.store.pool.connection() as conn:
        rows = await (await conn.execute(
            "SELECT snapshot->'history'->-1 AS quarter FROM turn_snapshots WHERE room=%s ORDER BY turn", (code,))).fetchall()
    return [r["quarter"] for r in rows]


@app.post("/api/rooms/{code}/commands/{kind}")
async def apply(code: str, kind: str, req: Request, body: dict = Body(...), user=Depends(identity)):
    code = code_value(code)
    key = req.headers.get("idempotency-key", "")
    if not ID_KEY.fullmatch(key):
        raise HTTPException(422, "Supply a valid Idempotency-Key.")
    try:
        validated = validate_command(kind, body)
        await limit(req.app, f"actions:{code}:{user['id']}", 110, 60)
        async with req.app.state.store.pool.connection() as conn:
            row = await (await conn.execute("SELECT * FROM game_rooms WHERE code=%s FOR UPDATE", (code,))).fetchone()
            if not row or user["id"] not in row["state"]["players"]:
                raise HTTPException(404, "Room not found or access unavailable.")
            dup = await (await conn.execute("SELECT version FROM command_keys WHERE room=%s AND actor=%s AND id=%s",
                                            (code, user["id"], key))).fetchone()
            if dup:
                return view(row, user["id"])
            s = row["state"]
            before = capture(s)
            step = command(s, row["host"], user["id"], kind, validated)
            if step:
                events = await advance(conn, row, user["id"], kind + ":resolve", before)
            else:
                await write_public_records(conn, code, s, before)
                await save(conn, row, s, user["id"], kind)
                events = [EVENTS.get(kind, "state_updated")]
                if kind == "decision" and validated.decision == "accept":
                    treaty = s["treaties"][validated.treaty]
                    if treaty["status"] == "active":
                        events.append("treaty_accepted")
            if kind in ("select", "ready"):
                changed = s["players"][user["id"]]
                await conn.execute("UPDATE game_players SET country=%s,ready=%s WHERE room=%s AND user_id=%s",
                                   (changed["country"], changed["ready"], code, user["id"]))
            await conn.execute("INSERT INTO command_keys VALUES (%s,%s,%s,%s)", (code, user["id"], key, row["version"]))
    except Denied as e:
        raise HTTPException(e.status, str(e)) from None
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    private = kind in ("message", "treaty", "decision") and "treaty_accepted" not in events
    await announce(req.app, row, ["state_updated"] if private else events)
    if private:
        if kind == "decision":
            parties = row["state"]["treaties"][validated.treaty]["parties"]
        else:
            parties = [row["state"]["players"][user["id"]]["country"], *validated.partners]
        await publish_private(req.app, row, parties, EVENTS[kind])
    return view(row, user["id"])


async def run_advisor(req, code, actor, prompt, legislation=False):
    s = public_room(await req.app.state.store.read(code_value(code), actor), actor)
    c = s["nation"]
    if not c:
        raise HTTPException(403, "Choose a nation before requesting advice.")
    fallback = local_draft(prompt) if legislation else local_advice(c, prompt)
    if not os.getenv("OPENAI_API_KEY"):
        return fallback
    budget = int(os.getenv("AI_BUDGET_PER_TURN", "5"))
    try:
        await limit(req.app, f"ai:{code}:{s['turn']}:{actor}", budget, 86400)
    except HTTPException:
        return fallback
    if legislation:
        task = "Map the proposal to one existing policy template, and summarize the fit. Use only the schema."
        data = {"proposal": prompt}
        return await provider.ask(task, data, Legislation) or fallback
    facts = {k: c[k] for k in ("name", "gdp", "debt", "inflation", "unemployment", "treasury", "resources", "accounts")}
    task = "Give a short, grounded economic observation and a clearly conditional forecast in simulation units."
    return await provider.ask(task, {"question": prompt, "country": facts, "market": s["prices"]}, Advisory) or fallback


@app.post("/api/rooms/{code}/advisor")
async def advisor(code: str, req: Request, body: Question, user=Depends(identity)):
    return await run_advisor(req, code, user["id"], body.prompt)


@app.post("/api/rooms/{code}/legislation")
async def legislation(code: str, req: Request, body: Question, user=Depends(identity)):
    return await run_advisor(req, code, user["id"], body.prompt, True)


@app.post("/api/rooms/{code}/diplomatic-reply")
async def diplomatic_reply(code: str, req: Request, body: Question, user=Depends(identity)):
    s = public_room(await req.app.state.store.read(code_value(code), user["id"]), user["id"])
    nation = s["nation"]
    if not nation:
        raise HTTPException(403, "Choose a delegation first.")
    fallback = DiplomaticReply(reply="Our delegation can review a formal proposal with a defined term, quantity and settlement schedule.")
    known = next((t for t in s["treaties"] if t["id"] == body.prompt), None)
    if not known:
        raise HTTPException(404, "Agreement not found.")
    other = next((c for c in s["countries"] if c["id"] in known["parties"] and c["id"] != nation["id"]), None)
    if not other or other["controlled"]:
        raise HTTPException(409, "Request this counterpart's response in the private channel.")
    if not os.getenv("OPENAI_API_KEY"):
        return fallback
    cap = int(os.getenv("AI_BUDGET_PER_TURN", "5"))
    try:
        await limit(req.app, f"ai:{code}:{s['turn']}:{user['id']}", cap, 86400)
    except HTTPException:
        return fallback
    terms = {k: known[k] for k in ("type", "resource", "quantity", "payment", "duration", "penalty", "status")}
    result = await provider.ask(
        "Write one short preliminary diplomatic statement from this fictional NPC about the supplied terms. "
        "Do not imply assent or invent reserves, money, commitments, or undisclosed facts.",
        {"delegation": other["name"], "specialties": other["specialty"], "terms": terms,
         "market_quote": s["prices"].get(known["resource"])}, DiplomaticReply)
    return result if result and 0 < len(result.reply.strip()) <= 430 else fallback


@app.websocket("/api/rooms/{code}/live")
async def live(ws: WebSocket, code: str):
    if not same_origin(ws) or not CODE.fullmatch(code):
        await ws.close(1008)
        return
    user = await ws.app.state.store.user(ws.cookies.get(COOKIE))
    row = await ws.app.state.store.read(code, user["id"]) if user else None
    if not row:
        await ws.close(1008)
        return
    await ws.accept()
    incoming = asyncio.create_task(ws.receive())
    try:
        async with ws.app.state.redis.pubsub() as pubsub:
            await pubsub.subscribe(f"room:{code}", f"room:{code}:{user['id']}")
            await ws.send_json({"version": row["version"], "events": ["connected"]})
            while True:
                if incoming.done():
                    frame = incoming.result()
                    if frame["type"] == "websocket.disconnect":
                        break
                    incoming = asyncio.create_task(ws.receive())
                notice = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1)
                if notice:
                    version, *events = notice["data"].split(",")
                    await ws.send_json({"version": int(version), "events": events})
    except (RedisError, RuntimeError, OSError):
        pass
    finally:
        incoming.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await incoming
        await publish(ws.app, code, row["version"], "player_disconnected")
