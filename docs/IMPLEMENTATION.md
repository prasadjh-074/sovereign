# Implementation progress

## Delivered

| Phase | Status |
| --- | --- |
| Foundation and rooms | Cookie-authenticated identities, private invite codes, 2–12 seats, spectators, country selection, readiness, host rules and saved rooms |
| Quarter simulation | Two seeded 24-nation catalogs, 16 commodities, production chains, price clearing, national accounts, postings, population groups, elections and scenario scoring |
| Policy and diplomacy | Validated fiscal plans, investments, policy and research catalogs, private bilateral and multilateral channels, structured contracts, counteroffers, sanctions, embargoes and assembly debate and voting |
| AI and reporting | Deterministic NPC priorities and memory, AI economic actions and contract evaluation, structured World Director shocks, source-linked simulated news and a private advisor with a no-key fallback |
| Interface | MapLibre with offline GeoJSON, map overlays and comparison, charts, trade register, strategic advisor, quarterly reports and campaign history |
| Integration and packaging | PostgreSQL migrations, Redis event routing and optional jobs, API and deployment docs, Compose build, local demo launcher, Pytest and Playwright suites |

## Verified

- The production frontend build completed with TypeScript checks.
- Twelve Pytest checks passed. Three separate campaigns ran for 100 turns each and reconciled resource and treasury postings every quarter.
- Two automated Playwright scenarios passed. Independent browser identities created and joined a private room, sent a private dispatch, signed and executed an oil treaty over three quarters, recovered after reload and kept the observer's state filtered. The training test exercised country selection, comparison, the advisor and custom-policy drafting.
- Interactive browser verification repeated the three-quarter shipment exercise. The local demo launcher restored the same identity, nation and quarter history after PostgreSQL-compatible storage, Redis, FastAPI and Vite restarted.
- Desktop and narrow viewport checks covered the map, layout and multiplayer controls.

## Limits and remaining checks

- The local stack uses PGlite with one database connection and Redis. The Compose YAML and build inputs were checked, but running the images on Docker and testing native PostgreSQL with multiple API workers remain to be done.
- The optional OpenAI transport, schemas and failure paths are wired. Live requests with an API key remain to be verified. Local AI resolves the entire campaign without a key. Cloud augmentation adds advice, policy mapping, preliminary dialogue and public editorial context. Core NPC decisions and world-event mechanics stay deterministic.
- A player resumes with the original browser session. Cross-device account recovery and independent login credentials are outside the implemented session model.
- Treaties use typed templates. A shipment includes one commodity and one payment per quarter. Multilateral compacts share a common term. The engine models elections as changes in governing coalition and conflict as a bounded strategic pressure.

## Arcade frontend

The command screen uses cream display lettering, coral controls, pixel typography and subtle scanlines. The atlas uses a warm cartographic palette and keeps category colors aligned with the overlay legends. The atlas fits the viewport while leaving a player's manually adjusted view in place.

The local PGlite launcher disables named prepared statements to avoid an intermittent collision while saving multiplayer turns. Browser checks covered widths from 320 to 1440 pixels, the atlas and the multiplayer dialog. The production frontend build, 12 Python checks and two Playwright scenarios passed.

### Globe artwork

Built-in ImageGen produced the original sprite. The optimized transparent asset is [meridian-globe.webp](../web/public/meridian-globe.webp).

> Create a single original transparent game sprite for SOVEREIGN, a geopolitical turn-based strategy console. A compact spherical fictional-world globe in 1990s 16-bit pixel art, clearly readable at 150 pixels high. Ochre-gold stylized continent masses, dark umber seas, parchment rim highlights, with a few muted moss-green pixels in the coastal shadows. A thin flattened orbital cartography ring passes behind and in front of the sphere, like an antique armillary globe, with a few small square coral registration markers. The globe must read as a clean circular silhouette and remain mostly golden; strict visible square pixel clusters, restrained 16-bit dithering, crisp high contrast, circa-1992 arcade cabinet graphics. Single asset centered, entire ring fully in frame, tight composition, true alpha transparency outside all art with no matte. No text, initials, logos, banners, screenshot elements, borders, vague glow, gradients, bright whites, characters, or additional objects. This is a small decorative illustration for the right quarter of a charcoal-and-coral game dashboard header.
