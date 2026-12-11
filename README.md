# SOVEREIGN

A turn-based strategy game about running a country. Keep your people supplied, trade with neighbors, and decide how to spend public money. You can practice on your own or play in a private room with friends.

![Guided practice screen with an oil offer, a turn button, and two national stats](docs/quick-start.jpg)

## Run the game

### With Docker

Install Docker with Compose. From the project folder, copy the example environment file, then open `.env` and set `POSTGRES_PASSWORD` to a unique password.

```sh
cp .env.example .env
docker compose up --build
```

Open [localhost:8080](http://localhost:8080). To stop the stack, run `docker compose down`. The named volumes keep saved games between restarts.

### Without Docker

On macOS or Linux, install Node.js 22.12 or later, Python 3.11–3.13, Redis, and curl.

```sh
./scripts/local-demo.sh
```

Open [127.0.0.1:5173](http://127.0.0.1:5173). The launcher starts FastAPI, Vite, Redis, and a local PGlite database. It keeps saved games and logs in `.runtime/`. Press Ctrl+C to stop it, or set `DEMO_PYTHON` to choose a Python executable.

The game runs without an OpenAI key. The optional advisor can use a key supplied in the server environment. See [configuration and deployment](docs/DEPLOYMENT.md).

## Play your first turn

1. Open the game. Guided practice starts as **Aurelia**, a country using more oil than it produces.
2. Click **Accept oil deal** to buy oil from a neighbor. The offer shows its cost and how many turns it lasts.
3. Click **End turn** to process shipments, production, and spending. The next screen shows how much oil arrived and how much you have left.

Practice has no turn timer. Choose **Open full dashboard** when you want to explore the map, economy, or diplomacy. Use **How to play** to return to the guide.

## Play with friends

1. Open **Multiplayer → Create room** and choose a game mode and turn timer.
2. Share the invite link or six-character code. Everyone joins on the same server, claims a country, and marks themselves ready. The host starts the game when at least two players are ready.
3. Review proposals and decide what to trade or fund. Click **Commit turn** when you’re ready. The game resolves the quarter once everyone commits or the timer runs out. Read **Turn briefing** to see what changed.

Use a regular window and an incognito window to test two players on one computer. To play on the same local network, set `LISTEN_ADDRESS=0.0.0.0` in the Docker `.env`, or run `WEB_HOST=0.0.0.0 ./scripts/local-demo.sh`. Open the host computer’s LAN address before copying the invite link. Resume through **Saved games** in the same browser profile.

## Development

The web client uses React, TypeScript, Vite, and MapLibre. FastAPI handles game commands and WebSocket updates. PostgreSQL stores rooms and turn results, and Redis distributes live updates.

| Folder | What’s inside |
| --- | --- |
| `web/` | Game interface, atlas assets, and browser tests |
| `server/` | API, simulation rules, database migrations, and Python tests |
| `scripts/` | Local demo launcher and map generation |
| `docs/` | [Architecture](docs/ARCHITECTURE.md), [API](docs/API.md), [deployment](docs/DEPLOYMENT.md), and [implementation status](docs/IMPLEMENTATION.md) |

### Tests

From the repository root, run the Python tests in a virtual environment:

```sh
cd server
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
```

To include API integration checks, start the local stack and run `TEST_API_URL=http://localhost:8080 python -m pytest -q` in the same shell. Substitute port `5173` for the launcher.

From the repository root in a separate shell, build the frontend and test a running stack:

```sh
cd web
npm ci
npm run build
npx playwright install chromium
TEST_URL=http://localhost:8080 npm test
```

The browser tests exercise a two-player trade across three quarters, reconnection and spectator access, and the guided first turn.
