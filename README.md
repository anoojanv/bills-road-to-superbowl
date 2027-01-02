# Buffalo Bills — The Road to Super Bowl LXI (v11 Architectural Liquid Glass & Auto-Sync Edition)

[![Deploy to Netlify](https://www.netlify.com/img/deploy/button.svg)](https://app.netlify.com/start/deploy?repository=https://github.com/anoojanv/bills-road-to-superbowl)

An **editorial cinema, single-page scrollable** interactive feature tracking the **2026 Buffalo Bills** (`13–2`, AFC East Champions, **`27.1%`** No. 1 Super Bowl LXI favorite, **`98.4%`** AFC No. 1 seed odds with Magic Number `1` entering Clinch Weekend — `WAS @ JAX` Saturday on NBC, `BUF @ MIA` Sunday on CBS) through New Highmark Stadium’s inaugural season on the road to **Super Bowl LXI** (SoFi Stadium, February 14, 2027) — powered by a zero-drift live ESPN + 20,000-trial Monte Carlo pipeline.

Built in a single self-contained `index.html` with zero external runtime dependencies—warm alabaster newsprint paper (`#FAF8F4` / `#FFFFFF` / `#F2EFE9`) juxtaposed with a full-bleed Velvet Midnight Orchard Park Screening Room (`#0B162C`), **Rigid Architectural Buffalo Liquid Glass ("Orchard Park Glass")** (tight `2–6px` machined radii, dual-rim specular steel-ice refraction, 2D sliding optical lenses with zero idle RAF, strict zero purple), scroll-choreographed Canvas 2D 3D architecture, animated final-minute turf replay, atmospheric ballistics (including SoFi Stadium), All-22 playbooks, luminous cubic-Bezier Sankey playoff ribbons, 2D rigid-body physics, exclusive single-active `IntersectionObserver` animation management (`<=1` active canvas loop at any scroll position, `0` under `prefers-reduced-motion: reduce`), strict Content-Security-Policy with **zero cold-load external requests**, a zero-dependency self-syncing Cloud Run server (`server.js`), and an in-browser Monte Carlo engine (`BillsSimEngine v3.0.0-auto`, calibrated to **15-game LOO Brier `0.1800`**).

## Single-Page Editorial Chapters

Navigate smoothly by scrolling or jumping from the refractive curtain-wall glass masthead (`Story · Season · Bracket · Highmark · Film`) topped by a GPU-scaled **Yardage Scroll Progress Filament (`0 YD → LXI`)** and inlaid `4px` crystal odds prism:

1. **Scroll-Driven 3D Architectural Flyover Opening (`#story`)**: Sticky 3-beat editorial opening (`I · Architectural Daylight → II · Wind Aerodynamics → III · Road to Super Bowl LXI`) pairing monumental serif display typography, a celebratory Gold-Foil **AFC No. 1 Seed Clinch Seal** (activates automatically on clinch or championship), three hairline-ruled live forecast figures (`13–2` Record, `98.4%` AFC No. 1 Seed, `27.1%` Win Super Bowl LXI), live kickoff & clinch watch ticker, and a floating 5-mode 3D model of New Highmark Stadium (`Architectural · X-Ray · Wind · Gameday · Snow`) with beveled `5px` architectural pins, skybox-glass inspector card, sliding optical lens toolbar, and instant manual override / `Sync with scroll` re-sync.
2. **Chapter I — The Season Story, Week 17 Clinch Brief & Christmas Miracle Replay (`#season`)**: Spring-magnified 22-week Season Vitrine ribbon with area-washed scoring trajectory and colored margin spires above a wide magazine Game Dispatch—auto-pivoting `>72h` postgame to **Next Up: Week 17 at Miami** (`WAS @ JAX` Today Clinch Watch, verified Hard Rock Stadium weather, Joe Brady’s Jan 1 starter stance, **Official Final Injury Report**, Field Physics & All-22 Playbooks), with one-click switching to **`← Relive Week 16 Christmas Miracle`** (animated 3-act **“The Final 90 Seconds in Denver”** turf replay, 25-point ESPN Game Flow curve, and verified embeddable `9:47` All-Access Mini Movie) and full **Playoff-Mode** preview/recap support through Super Bowl LXI.
3. **Chapter II — Playoff Constellation, Shareable Brackets & Poster Export (`#bracket`)**: Full-width 14-team playoff bracket wired directly to `ENGINE.PLAYOFF_STATE` (`FINAL` score pods, live scheduled kickoff/TV metadata, Wild Card Bye & `TBD` guards, `CLINCHED` Orchard Park path strip), animated SVG Sankey light pulses, **16/16 authentic NFL Divisional re-seeding**, sculpted brushed-gold **Lombardi Trophy** vitrine with optical caustic rim, Matchup Scout frosted glass drawer with automatic 2026 regular-season H2H citations, **Shareable Bracket Links (`#b=v1;...`)** with strict allowlist validation, **1-Click `1200×675` Offline Canvas 2D Bracket Poster PNG Export**, and collapsible **Customize Team Ratings & Model Notes**.
4. **Chapter III — New Highmark Monograph, Live Rushing Crown Duel & Foil-Glass Roster (`#highmark`)**: Interactive West→East wind-tunnel & hydronic snow-melt cross-section (`0–45 mph` Lake Erie wind slider + Lake-Effect Snow toggle), followed by the **Live 2026 NFL Rushing Crown Watch** (`Jahmyr Gibbs 1,564` vs. `James Cook III 1,497` vs. `Chuba Hubbard 1,478` with interactive `Full Workload` vs. `Rest Wk 18` sliding glass toggle), laminated **Collector Foil-Glass Roster Plates** (unified coalesced pointer-specular edge caustics + `<=3.8deg` 3D tilt, Royal/Red corner registration ticks, live injury/milestone badges, slide-over player dossiers), and a 4-era Franchise Lineage timeline (`1964–1965` to `2026–2027`).
5. **Chapter IV — Smoked-Ice Midnight Screening Room & Tailgate Epilogue (`#film` / `#tailgate`)**: Crosses a full-bleed Twilight Threshold into a Velvet Midnight Orchard Park Screening Room (`#0B162C`, adaptive smoked-ice glass masthead) framing **47 verified official 2026 films** (`Featured Reels (22)` led by the `9:47` Week 16 All-Access Mini Movie + `Every 2026 Game (15)`) via click-to-play `youtube-nocookie.com` embeds with strict 1-iframe teardown and zero cold-load external requests—emerging onto warm alabaster paper for the interactive Bills Mafia folding-table slingshot physics epilogue and quiet colophon with optional manual `/api/status` freshness check.

## Automated Post-Game Live Sync & Zero-Drift Cloud Run Architecture

After every NFL game window through Super Bowl LXI, **GitHub Actions** (`.github/workflows/auto-update.yml`) runs [`scripts/update_site.py`](scripts/update_site.py) (pure Python 3.11+ stdlib, zero pip dependencies):

- **Scheduled Post-Game Windows**: 10 targeted UTC cron triggers across Thursday/Friday/Saturday/Sunday/Monday NFL finish windows plus a daily `14:00 UTC` catch-up run and manual `workflow_dispatch` (`force` / `dry_run`).
- **Live ESPN Ingestion & 20,000-Trial Monte Carlo**: Pulls all 2026 regular-season and postseason scores, standings, Bills player stats, live NFL rushing leaders (`rushingRace`), linescores, box scores, and win-probability curves; recomputes 32-team SRS/Pythagorean/Record ratings (with playoff rating parity), 20,000-trial playoff probabilities, paired-CRN pivotal games, AFC No. 1 clinch triggers, and LOO Brier calibration.
- **Safe Atomic Sentinel Injection**: Atomically refreshes the 3 `AUTO_UPDATE:*` sentinel blocks (`__BILLS_DATA__`, `__BILLS_SIM_VERIFIED__`, `__BILLS_SIM_ENGINE_STATE__`) inside `index.html`, validates all 32-team probability invariants + `node --check` + live `BillsSimEngine` smoke execution before writing, and exits cleanly with `STATUS: NO_CHANGES` when nothing changed.

```bash
# Offline validation of sentinel blocks, invariants, JS syntax & BillsSimEngine smoke test
python3 scripts/update_site.py --verify-only

# Check live ESPN API & run full 20,000-trial simulation without modifying index.html
python3 scripts/update_site.py --dry-run

# Sync index.html idempotently when scores, standings, stats, rushing leaders, or odds change
python3 scripts/update_site.py
```

## Running Locally & Zero-Drift Cloud Run Serving

`server.js` is a zero-dependency Node.js 22+ HTTP server (`http`, `fs`, `path`, `zlib`, `crypto`, global `fetch`) that boots instantly (`0ms` blocking delay) from the bundled `index.html`, then stays automatically synchronized with `origin/main` via non-blocking **5-minute conditional `ETag` Stale-While-Revalidate** (`If-None-Match` → `304` zero-cost check) gated by strict HTML boundary, 3-sentinel JSON, 32-team invariant, and monotonic `lastSyncedUtc` freshness checks before atomically swapping its pre-gzipped in-memory buffer—so Cloud Run never drifts behind GitHub Actions post-game commits:

```bash
# Start the zero-dependency Node.js server (defaults to PORT=8080; set UPSTREAM_INDEX_URL=off for offline local dev)
npm start

# Endpoints
#   GET /            -> Pre-cached gzip-compressed index.html with browser ETag/304 & strict CSP headers
#   GET /healthz     -> {"status":"ok"}
#   GET /api/status  -> Live synced Bills record, 20k-trial odds, rushing leader, calibration & syncSource JSON
#   GET /favicon.ico -> Inline Charging Buffalo architectural SVG icon (HTTP 200)
#   GET /og-card.svg -> Dynamic 1200x630 editorial OpenGraph cover card reflecting live Bills record & SB LXI odds
```

- **Google Cloud Run**: `package.json`, `server.js`, and `.gcloudignore` are pre-configured for zero-dependency Node.js 22+ source deploys (`npm start` → `node server.js`, `PORT`, `K_SERVICE` host binding, graceful `SIGTERM`/`SIGINT`).
- **Netlify**: `netlify.toml` is pre-configured with `publish = "."`, strict security headers, and instant revalidation caching for `index.html`.
