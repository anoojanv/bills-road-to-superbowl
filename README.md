# Buffalo Bills — The Road to Super Bowl LXI (v10 Awe Editorial Cinema Edition)

[![Deploy to Netlify](https://www.netlify.com/img/deploy/button.svg)](https://app.netlify.com/start/deploy?repository=https://github.com/anoojanv/bills-road-to-superbowl)

An **editorial cinema, single-page scrollable** interactive feature tracking the **2026 Buffalo Bills** (`13–2`, AFC East Champions, **`27.0%`** No. 1 Super Bowl LXI favorite, **`98.7%`** AFC No. 1 seed odds with Magic Number `1` entering Week 17 after defeating Denver `24–20` on Christmas Day and Jacksonville beating Dallas `30–24` on Week 16 SNF) through New Highmark Stadium’s inaugural season on the road to **Super Bowl LXI** (SoFi Stadium, February 14, 2027) — backed by an automated post-game live data and 20,000-trial Monte Carlo pipeline.

Built in a single self-contained `index.html` with zero external runtime dependencies—warm alabaster newsprint palette (`#FAF8F4` / `#FFFFFF` / `#F2EFE9`) juxtaposed with a full-bleed Velvet Midnight Orchard Park Screening Room (`#0B162C`), editorial serif display typography paired with humanist sans-serif prose, scroll-choreographed Canvas 2D 3D architecture, animated final-minute turf replay, atmospheric ballistics, All-22 playbooks, luminous cubic-Bezier Sankey playoff ribbons, 2D rigid-body physics, exclusive single-active `IntersectionObserver` animation management (`<=1` active canvas loop at any scroll position, `0` at rest and under `prefers-reduced-motion: reduce`), strict Content-Security-Policy with **zero cold-load external requests**, a zero-dependency Node.js production server (`server.js`), and a live in-browser Monte Carlo engine (`BillsSimEngine v3.0.0-auto`, calibrated to **15-game LOO Brier `0.1799`**).

## Single-Page Editorial Chapters

Navigate smoothly by scrolling or jumping from the adaptive sticky masthead (`Story · Season · Bracket · Highmark · Film`) topped by a GPU-scaled **Yardage Scroll Progress Filament (`0 YD → LXI`)**:

1. **Scroll-Driven 3D Architectural Flyover Opening (`#story`)**: Sticky 3-beat editorial opening (`I · Architectural Daylight → II · Wind Aerodynamics → III · Road to Super Bowl LXI`) pairing monumental serif display typography, three hairline-ruled live forecast figures (`13–2` Record, `98.7%` AFC No. 1 Seed, `27.0%` Win Super Bowl LXI), live kickoff & clinch watch line (`Sat Jan 2 · Commanders at Jaguars` & `Sun Jan 3 · Bills at Dolphins`), pure-CSS Lake-Erie snow-silk atmosphere, and a borderless floating 5-mode 3D model of New Highmark Stadium (`Architectural · X-Ray · Wind · Gameday · Snow`) with sunlit golden canopy shimmer, luminous Lombardi Gold drive arcs, 360° drag orbit, 5 architectural pins, and instant manual override / `Sync with scroll` re-sync (gracefully unpinned on mobile).
2. **Chapter I — The Season Story & Christmas Miracle Replay (`#season`)**: Spring-magnified 22-week Season Vitrine ribbon with area-washed scoring trajectory, colored margin spires, and hover score previews above a wide magazine Game Dispatch—defaulting to the **Week 16 Christmas Classic at Denver (`24–20`)** featuring the animated **“The Final 90 Seconds in Denver”** 3-act 46-yard diving TD & Terrel Bernard Peanut Punch turf replay canvas (`0` RAF at rest, exclusive RAF during playback), editorial drop-cap recap, quarter-by-quarter line score, interactive 25-point ESPN play-by-play Game Flow curve, box-score comparisons, and inline click-to-play `5:01` highlights, with one-click switching to **Next Up: Week 17 at Miami** (`WAS @ JAX` & `BUF @ MIA` live Clinch Watch, 4 game-script presets, and Field Physics & All-22 Playbooks).
3. **Chapter II — Luminous Liquid-Ink Playoff Constellation (`#bracket`)**: Framed by a full-bleed Marv Levy pull-quote interlude and oversized `LXI` parallax watermark, showcasing the full-width 14-team playoff bracket with animated pure-CSS SVG traveling light pulses, 14-team hover rack-focus path tracing, a sculpted brushed-gold **Lombardi Trophy** medallion with light-sweep shimmer, celebratory Orchard Park ribbon bursts on `Bills Win LXI` or `100.0%` #1 Seed clinches, **16/16 authentic NFL Divisional re-seeding**, Matchup Scout slide-over drawer, top-5 pivotal game quick-flips, and collapsible **Customize Team Ratings & Model Notes** (`15g` LOO Brier `0.1799`).
4. **Chapter III — New Highmark Monograph & Print-Foil Roster Plates (`#highmark`)**: Architectural monograph spread pairing the interactive West→East wind-tunnel & hydronic snow-melt cross-section (`0–45 mph` Lake Erie wind slider + Lake-Effect Snow toggle) with inaugural stadium facts, followed by tactile **Print-Foil Collector Roster Plates** (pointer-tracked `<=3.8deg` 3D tilt, warm gold foil sheen, giant ghost jersey numerals `17`/`4`/`10`/`2`/`86`/`50`/`43`/`24`, impact bars, and slide-over player dossiers) and a 4-era Franchise Lineage timeline (`1964–1965` to `2026–2027`).
5. **Chapter IV — Velvet Midnight Screening Room & Tailgate Epilogue (`#film` / `#tailgate`)**: Crosses a full-bleed Twilight Threshold interlude into a deep Orchard Park stadium-night Screening Room (`#0B162C`, adaptive midnight masthead) featuring a centered 16:9 theater and horizontal sprocket cinema filmstrip for all **42 verified 2026 YouTube clips** (`Featured Reels (17)` and `Every 2026 Game (15)`) via click-to-play `youtube-nocookie.com` embeds with immediate teardown and zero cold-load external requests—emerging back onto warm alabaster paper for the interactive Bills Mafia folding-table slingshot physics epilogue and quiet magazine colophon.

## Automated Post-Game Live Sync (GitHub Actions + ESPN API)

After every NFL game window through Super Bowl LXI, **GitHub Actions** (`.github/workflows/auto-update.yml`) runs [`scripts/update_site.py`](scripts/update_site.py) (pure Python 3.11+ stdlib, zero pip dependencies):

- **Scheduled Post-Game Windows**: 10 targeted UTC cron triggers across Thursday/Friday/Saturday/Sunday/Monday NFL finish windows plus a daily `14:00 UTC` catch-up run and manual `workflow_dispatch` (`force` / `dry_run`).
- **Live ESPN Ingestion & 20,000-Trial Monte Carlo**: Pulls all 2026 regular-season and postseason scores, standings, Bills player stats, linescores, box scores, and win-probability curves; recomputes 32-team SRS/Pythagorean/Record ratings, 20,000-trial playoff probabilities, paired-CRN pivotal games, AFC No. 1 clinch triggers, and LOO Brier calibration.
- **Safe Atomic Sentinel Injection**: Atomically refreshes the 3 `AUTO_UPDATE:*` sentinel blocks (`__BILLS_DATA__`, `__BILLS_SIM_VERIFIED__`, `__BILLS_SIM_ENGINE_STATE__`) inside `index.html`, validates all 32-team probability invariants + `node --check` + live `BillsSimEngine` smoke execution before writing, and exits cleanly with `STATUS: NO_CHANGES` when nothing changed.

```bash
# Offline validation of sentinel blocks, invariants, JS syntax & BillsSimEngine smoke test
python3 scripts/update_site.py --verify-only

# Check live ESPN API & run full 20,000-trial simulation without modifying index.html
python3 scripts/update_site.py --dry-run

# Sync index.html idempotently when scores, standings, stats, or odds change
python3 scripts/update_site.py
```

To trigger manually on GitHub: open **Actions → Auto-Update NFL Results & 20k-Trial Odds → Run workflow**.

## Running Locally & Deployment

`server.js` is a zero-dependency Node.js 22+ HTTP server (`http`, `fs`, `path`, `zlib`) that pre-loads and gzip-caches `index.html` on startup, enforces strict CSP and security headers matching `netlify.toml`, and exposes `/healthz` and `/api/status`:

```bash
# Start the zero-dependency Node.js server (defaults to PORT=8080)
npm start

# Endpoints
#   GET /            -> Pre-cached gzip-compressed index.html with strict CSP headers
#   GET /healthz     -> {"status":"ok"}
#   GET /api/status  -> Live synced Bills record, 20k-trial odds, clinch status & next-game JSON
```

- **Google Cloud Run**: `package.json`, `server.js`, and `.gcloudignore` are pre-configured for zero-dependency Node.js 22+ source deploys (`npm start` → `node server.js`, `PORT`, `K_SERVICE` host binding, graceful `SIGTERM`/`SIGINT`).
- **Netlify**: `netlify.toml` is pre-configured with `publish = "."`, strict zero-external-origin CSP & security headers, and instant revalidation caching for `index.html`.
