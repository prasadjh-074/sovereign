# Deployment and operations

The Compose file builds an unprivileged static web server and a non-root API image. It starts the application only after PostgreSQL and Redis pass readiness checks. Data services live on an internal network and have persistent volumes. [Docker Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/)

## Deploy behind HTTPS

1. Install Docker Engine with Compose v2 on the server. Check that the checked-out source matches the version you plan to run.
2. Copy `.env.example` and set `POSTGRES_PASSWORD` to a unique 32-byte random secret. Keep the file readable only by the operator. Leave `LISTEN_ADDRESS=127.0.0.1` when the TLS proxy runs on the same host.
3. For a public domain such as `game.example.com`, set `APP_ORIGINS=https://game.example.com`, `TRUSTED_HOSTS=game.example.com` and `COOKIE_SECURE=1`.
4. Run `docker compose up -d --build`. Check `docker compose ps` and `curl --fail http://127.0.0.1:8080/api/health`. If a trusted host is configured, pass its `Host` header in the check.
5. Route HTTPS from your edge proxy to `http://127.0.0.1:8080`. Preserve the browser's Host and Origin and forward WebSocket Upgrade on the `/api/rooms/` routes. Use a WebSocket idle timeout of at least 70 seconds. Terminate TLS at the edge and accept HTTP only for redirects. Configure trusted proxy ranges explicitly if you enable forwarded-client rate limits.
6. Run the Pytest API and Playwright suites against staging before exposing the deployment. Use test-only identities and rooms.

The API uses libpq environment variables in Compose. For an external database, set `DATABASE_URL` directly on the API service and use a TLS-verified connection for a remote PostgreSQL server. Apply the equivalent private routing and auth to a managed Redis URL. Enable access controls at the TLS edge if you want a closed deployment.

## Operations

- `docker compose logs -f api web` follows application logs. Health endpoints return a non-success status when dependencies fail.
- Back up PostgreSQL with `docker compose exec -T db pg_dump -U sovereign -Fc sovereign > sovereign.dump`. Test restoring into an isolated database before you rely on the backup.
- Database migrations run under an advisory lock at API startup. Back up the database before upgrading. Rebuild with `docker compose up -d --build`.
- Put any OpenAI key in the server environment or your secret manager. A blank key enables the built-in advisor and simulation. Set `AI_BUDGET_PER_TURN` for player requests and `AI_ROOM_BUDGET_PER_TURN` for optional editorial work.
- For a campaign restart, leave the volumes in place and use `docker compose down` followed by `docker compose up -d`.
- Monitor database disk usage for long campaigns. Detailed turn snapshots, postings and accounting projections deliberately accumulate. Configure your backup schedule and retention at the hosting layer.
