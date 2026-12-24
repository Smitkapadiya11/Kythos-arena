# Snow Fight: One More Throw

A third-person snowball fight for Android by [KAPADIYA TECH LABS](https://kapadiya.tech). Play alone against the computer, or with up to ten friends on one Wi-Fi network or hotspot.

| Path | What |
| --- | --- |
| [`unity/`](unity/README.md) | The game (Unity) |
| `store/` | Google Play listing, pictures and the signed release build |
| `public/` | Website pages, with the privacy policy |
| `godot/` | The earlier Godot version, no longer developed |
| `src/`, `server/`, `scripts/` | The first browser prototype, described below |

---

## First prototype: Scrapstorm Arena (v0.1, browser)

Original mobile-friendly arena brawler: robots and creature-bots throw charged energy orbs.
Working name is a placeholder. Design doc: https://claude.ai/artifact/SBs7isfLJtYAUZPfrpztwn

- 6 robots: Bolt, Tanko, Zipp, Mossbot, Pincer, Glimmer (each with a special)
- 3 modes: Team Deathmatch 5v5, Free-for-All 10, AI Gauntlet (you vs 15 hard bots)
- 5 maps: Rustyard Foundry, Frostbyte Glacier, Neon Rooftops, Overgrown Ruins, Magma Core
- Desktop: WASD, mouse aim, hold click to charge, release to throw, Space dash, E special, Tab scores
- Phone: left thumb moves, right thumb drags to aim and releases to throw, tap right side for an auto-aimed quick throw

## Layout

| Path | What |
| --- | --- |
| `src/shared/` | Game rules, robots, maps, bot AI, network snapshot format (runs in browser and server) |
| `src/client/` | Three.js renderer, controls, menus/HUD, sound |
| `server/index.ts` | WebSocket game server: rooms, matchmaking, bots fill empty slots |
| `scripts/simtest.ts` | Headless bot-vs-bot matches on every mode and map |

## Run locally

```bash
npm install
npm run dev            # game at http://localhost:5173
npm run server         # game server at ws://localhost:8787
# open http://localhost:5173/?server=ws://localhost:8787 to test online play
npx tsx scripts/simtest.ts
```

## Deploy

1. **Game server on Render**: push this folder to a GitHub repo, then in Render choose New > Blueprint and pick the repo (uses `render.yaml`). Health check: `https://<your-service>.onrender.com/health`.
   Free tier sleeps after 15 minutes idle and takes about a minute to wake.
2. **Website on Vercel**: import the same repo (Vite is auto-detected, output `dist`). Add env var
   `VITE_SERVER_URL=wss://<your-service>.onrender.com` and redeploy. Players only use the Vercel link.

AI Gauntlet and vs-bots modes work without the server.

## Android (later)

Wrap the built `dist/` with Capacitor (`npx cap add android`) or a Trusted Web Activity, then upload to Play Console.
