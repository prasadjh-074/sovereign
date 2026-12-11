# API and live updates

FastAPI serves an interactive reference at `/api/docs` and OpenAPI at `/api/openapi.json`. All calls use same-origin JSON. Player sessions use an HTTP-only cookie. Keep it in your cookie jar when testing with an HTTP client.

## REST routes

| Method and path | Use |
| --- | --- |
| GET `/api/health` | Check database and Redis readiness |
| GET `/api/catalog` | List the resources, policy templates, research, treaty types and victory paths |
| POST `/api/session` | Start or rename a session with `{"name":"Ada"}` |
| GET `/api/session` | Get the current display name |
| GET `/api/rooms` | List saved games for the current identity |
| POST `/api/rooms` | Create a private room with `{"name":"Meridian Pact","config":{"seconds":0},"seed":19}` |
| POST `/api/rooms/{code}/join` | Join with `{"spectator":false}` or `{"spectator":true}` |
| GET `/api/rooms/{code}` | Retrieve the caller's filtered state and current revision |
| GET `/api/rooms/{code}/history` | Retrieve completed quarters and public historical metrics |
| POST `/api/rooms/{code}/commands/{verb}` | Submit a validated room command |
| POST `/api/rooms/{code}/advisor` | Request private advice with `{"prompt":"Why is my inflation increasing?"}` |
| POST `/api/rooms/{code}/legislation` | Map a proposal to a bounded policy template with `{"prompt":"Fund chipmaking"}` |
| POST `/api/rooms/{code}/diplomatic-reply` | Request a preliminary AI reaction with `{"prompt":"T1-2"}` |

## Commands

Send a fresh `Idempotency-Key` header with at least 10 URL-safe characters for each intent. Reuse the key on retry. Commands in an active game include the currently displayed `turn`. The server returns the caller's filtered room view. An obsolete turn receives HTTP 409.

| Verb | Representative body |
| --- | --- |
| `select` | `{"country":"N01"}` |
| `ready` | `{"ready":true}` |
| `start` | `{}` |
| `configure` | A complete configuration from the room view, with the host's changes |
| `plan` | `{"turn":1,"category":"budget","value":"austerity"}` |
| `plan` | `{"turn":1,"category":"investment","value":"oil","amount":12}` |
| `plan` | `{"turn":1,"category":"policy","value":"chip_subsidy"}` |
| `plan` | `{"turn":1,"category":"research","value":"renewables"}` |
| `message` | `{"turn":1,"partners":["N02"],"body":"We seek a stable oil supply."}` |
| `treaty` | `{"turn":1,"partners":["N02"],"type":"Trade","resource":"oil","direction":"buy","quantity":5,"payment":4,"duration":3,"penalty":2}` |
| `decision` | `{"turn":1,"treaty":"T1-2","decision":"accept"}` |
| `restrict` | `{"turn":1,"target":"N02","kind":"embargo","duration":3}` |
| `resolution` | `{"turn":1,"title":"Emergency grain assistance","type":"Relief fund","target":"N02","text":"Support a recovering producer."}` |
| `debate` | `{"turn":1,"resolution":"A1-1","body":"Our delegation supports the proposal."}` |
| `vote` | `{"turn":1,"resolution":"A1-1","position":"yes"}` |
| `commit`, `unlock` | `{"turn":1}` |

A `treaty` counteroffer accepts `previous` and keeps the same participants. A `plan` removes a queued budget, policy or research choice using `value:null`. Set an investment's `amount` to zero to remove it. The default treaty termination rule permits unilateral notice. Loans require at least two quarters, and a completed technology license settles in one quarter.

## WebSocket

Connect to `/api/rooms/{code}/live` in the same browser session. Each notice looks like `{"version":14,"events":["turn_resolved","market_updated","breaking_news","turn_started"]}`. State follows via a fresh authorized GET. Private message and proposal notifications go to the participants. Global events report player joins, disconnects, readiness, accepted public agreements, quarter starts and results. Reconnect after interruptions and use the current REST revision to recover missed notices.
