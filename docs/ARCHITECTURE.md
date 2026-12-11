# Architecture

## Runtime and data

React and TypeScript render the command interface. Vite and Tailwind build the client. MapLibre draws bundled GeoJSON with map overlays computed from filtered room data. The fictional map is original. The Earth sandbox uses Natural Earth small-scale geometry packaged through World Atlas. Every country statistic is fictional and seeded. [Natural Earth](https://www.naturalearthdata.com/downloads/110m-cultural-vectors/) · [World Atlas](https://github.com/topojson/world-atlas)

FastAPI authorizes commands and holds the room row lock during every mutation. A canonical room document preserves ordering and deterministic reloads. The migration defines relational tables and transactional projections for identities, memberships, country data, economic history, agreements, diplomacy, policy, votes, world events, reports, AI state, audit records and ledger postings. Every completed quarter has one unique snapshot. Room lookup indexes support reconnect and the deadline scheduler.

Redis distributes revision notices across API workers, bounds request and model usage, and queues optional editorial jobs. When a live notice is missed, browser polling and reconnect refresh the revision from PostgreSQL. Clients receive only the fields permitted for their room identity and country. The engine runs in one database transaction even when several clients commit simultaneously.

## Quarter stages

1. Read the world briefing and latest reports.
2. Queue a fiscal stance, policy, research or industry investment.
3. Negotiate treaties and chat privately, and discuss or vote on assembly decisions.
4. Commit to lock the country's actions. All human commitments or a timed deadline trigger resolution. A committed player can unlock only while the same turn is still open.
5. Resolve policies, research, assembly votes and contract settlement. Run production, inventory use, price clearing and national accounts. Apply continuing shocks and domestic responses.
6. Publish the results, write the snapshot and begin the next quarter or calculate final standings.

Management and diplomacy remain open together before commitment. This lets players negotiate in response to budget and supply decisions within a single deadline.

## Economic rules

Each country uses game credits and abstract resource units. Resource production consumes its recipes before final consumption. Contemporaneous upstream output can feed downstream production. Each shipment posts equal and opposite quantity changes, and settlement posts the payment in the opposite direction. Consumption, production, stock losses, taxes, bond proceeds and spending are posted against documented counterpart accounts. Contract execution checks funding and stock before posting either side.

GDP is the sum of household consumption, investment, government spending and net exports. Budget balance is revenue less government expenditure and interest. Reserves carry over after domestic use, trade, production and storage attrition. Unmet demand lowers productivity, shifts price levels, affects employment and approval, and carries forward through the supply-stress index. Price clearing combines global production, reserves, domestic consumption and industrial demand. Price and public indices have explicit bounds.

The room seed and quarter seed NPC choices, ballot behavior and world events. Policy and research changes use catalog effects. World events are forecast a quarter ahead and can affect credit costs, output or yields. Diplomatic restrictions alter the cost or eligibility of trade. High tensions can trigger abstract fiscal and quality-of-life setbacks when the host enables conflict.

## Victory

The game averages the host-selected path scores and breaks ties by stable country identifier. Every path uses a 0–100 scale.

| Path | Measures |
| --- | --- |
| Prosperity | Change from opening GDP and the inflation penalty |
| Diplomacy | International influence and reputation |
| Innovation | Research capacity and completed technologies |
| Sustainability | Lower emissions and energy security |
| Human development | Quality of life, equality and approval |
| Resilience | Energy security, food security and stability |

The source of these formulas is `server/sovereign/engine.py`. The campaign results show the breakdown per country, and the timeline reads saved quarterly headlines.

## AI boundaries

The default AI runs locally and deterministically. NPCs score treaties using their own reserves and treasury, public market quotes, partner reputation and remembered relationships. They submit policy and investment decisions through the same engine. The World Director derives warnings from simulated conditions, with bounded effects and regional exposure. Global News builds verified articles from event and contract records.

An optional OpenAI provider returns structured advice, policy mappings, preliminary diplomatic language and public editorial context. The server validates provider schemas, limits requests by room or country and falls back on provider failure. Core economic outcomes, world-event mechanics, executed contracts and original headlines remain engine-generated. The provider receives authorized facts for the specific task and has no game mutation tools. [OpenAI Structured Outputs](https://platform.openai.com/docs/guides/structured-outputs)
