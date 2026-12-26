# Buffalo Bills — Road to Super Bowl LXI (`FIELD OS` v8 Live Auto-Updating Edition)

[![Deploy to Netlify](https://www.netlify.com/img/deploy/button.svg)](https://app.netlify.com/start/deploy?repository=https://github.com/anoojanv/bills-road-to-superbowl)

A **light-mode**, zero-scroll, 100% self-contained single-file **Spatial Studio** (`FIELD OS`) tracking the **2026 Buffalo Bills** (`13–2`, AFC East Champions, **AFC #1 Seed Magic Number: 1** after the Christmas Day `24–20` comeback at Denver) through the inaugural season of New Highmark Stadium on the road to **Super Bowl LXI** (SoFi Stadium, February 14, 2027) — powered by an **automated post-game GitHub Actions live data & Monte Carlo pipeline**.

Built with zero external runtime dependencies—pure Vanilla HTML/CSS/JS, custom 3D Canvas 2D rendering, RK2 atmospheric ballistics (auto-adapting across Denver `5,280 ft`, Miami `76°F`, New Highmark canopy & SoFi dome), animated All-22 turf playbooks, dynamic Sankey SVG probability ribbons, 2D rigid-body physics, synthesized Web Audio micro-sounds, and a live in-browser Monte Carlo NFL simulation engine (`BillsSimEngine v3.0.0-auto`, calibrated to **15-game LOO Brier `0.1679`**), all unified inside a single-viewport spatial architecture with **zero cold-load external requests**.

## Automated Post-Game Live Sync (GitHub Actions + ESPN API)

After every NFL game window through Super Bowl LXI, **GitHub Actions** (`.github/workflows/auto-update.yml`) automatically runs [`scripts/update_site.py`](scripts/update_site.py) (100% pure Python 3.11+ stdlib, zero pip dependencies):

- **Scheduled Post-Game Windows**: 10 targeted UTC cron triggers across Thursday/Friday/Saturday/Sunday/Monday NFL finish windows plus a daily `14:00 UTC` catch-up run, plus one-click manual `workflow_dispatch` (`force` / `dry_run` inputs).
- **Live ESPN Ingestion**: Pulls all 2026 regular-season (`seasontype=2`, Weeks 1–18) and postseason (`seasontype=3`, Wild Card through Super Bowl LXI) scores, standings (sorted strictly by numeric `playoffSeed`), live Bills player stats, box scores, linescores, and 25-point ESPN play-by-play win probability curves.
- **20,000-Trial Monte Carlo & Playoff Locking**: Recomputes 32-team SRS/Pythagorean/Record ratings, runs `20,000` full season + re-seeded 14-team NFL playoff simulations (automatically locking completed playoff rounds as January & February unfold), recomputes paired-CRN High-Leverage Games & AFC #1 Seed clinch triggers, and updates N-game Leave-One-Out Brier calibration.
- **Safe Atomic Sentinel Injection & Idempotency**: Atomically updates only the 3 `AUTO_UPDATE:*` sentinel blocks (`__BILLS_DATA__`, `__BILLS_SIM_VERIFIED__`, `__BILLS_SIM_ENGINE_STATE__`) inside `index.html`, preserves curated editorial recaps & verified YouTube clips, validates all 32-team probability invariants + `node --check` + live `BillsSimEngine` smoke execution before writing, and exits cleanly with `STATUS: NO_CHANGES` (zero noisy commits) when no new games have completed.

### Running the Updater Locally or Manually

```bash
# Check live ESPN API & run full 20,000-trial simulation without modifying index.html
python3 scripts/update_site.py --dry-run

# Sync index.html only if scores, standings, stats, or odds changed (idempotent)
python3 scripts/update_site.py

# Force a full refresh of all 3 sentinel blocks in index.html
python3 scripts/update_site.py --force

# Fast offline validation of sentinel blocks, invariants, JS syntax & BillsSimEngine smoke test
python3 scripts/update_site.py --verify-only
```

To trigger a live sync manually on GitHub: open **Actions → Auto-Update NFL Results & 20k-Trial Odds → Run workflow** (optionally check `force` or `dry_run`).

## 5 Spatial Worlds + Hardware Spatial Navigation

Switch instantaneously across all 5 full-viewport worlds via the **Morphing Yard-Line Hardware Dock**, keyboard shortcuts (`1`–`5`, `[` / `]`), **Mission-Control Spatial Overview** (`0` / `` ` `` — featuring the live `AUTO-SYNC` freshness indicator), or **Instant Command Palette** (`⌘K` / `Ctrl+K` / `/`):

1. **Lens 01 — `STADIUM` (Full-Bleed 5-Mode 3D New Highmark Stadium + Dynamic Live Launch Slip)**: Pure Canvas 2D depth-sorted 3D maquette of Populous's `$2.1B` New Highmark Stadium filling `100%` of the desktop Alpine Snow-Paper canvas (`#F7F8FC`). Auto-cycles across **5 live 3D modes** (`Architectural`, `X-Ray Bowl`, `Aerodynamics`, `Gameday Pulse`, and `Snow Blizzard`), with 360° inertial orbit, **5 clickable architectural pins**, dynamic live LED ribbon & #1-seed clinch boards, monumental verified Monte Carlo odds (`99.1% #1 Seed`, `25.7% Win Super Bowl LXI`), a persistent zero-RAF dynamic **Next-Game Countdown Clock** (`WK 17 @ MIA · T-8D · CBS`), and a live auto-adapting launch slip (`BUF -15.5 · 46.5`, `CLINCH: JAX@DAL`, `W 24–20 @ DEN`, primary leverage quick-flip, and **`War Room →`**).
2. **Lens 02 — `FIELD` (100-Yard Season Highway + Post-Game Recap + Dynamic Venue War Room)**: Dynamically spotlights the latest completed Bills game within 48 hours (**Week 16 `@ DEN` `W 24–20 FINAL`** with Q1–Q4 `3-7-0-14` vs `3-3-3-11`, real 25-pt **ESPN Play-by-Play** win-probability curve, verified box-score telemetry, live **Magic #1 Clinch Watch** strip, official Christmas Day `5:01` Highlights film slate, 1-click **`NEXT UP: WK 17 @ MIA →`**, and 1-click **`5,280 ft Lab →`** toggle) before automatically pivoting to `DATA.nextGame`. Inside the **Gameday War Room** (`Wk 17 @ MIA`), pure-Canvas-2D RK2 ballistics adapt to **Hard Rock Stadium `10 ft / 76°F`** (`-6.2% ρ` vs. Orchard Park `32°F` winter air), paired with **3 Animated All-22 X's & O's Playbooks**, a **4-Preset Game-Script Simulator**, CRN leverage bars, and a live **Clinch Watch `JAX | AUTO | DAL`** flip switch.
3. **Lens 03 — `BRACKET` (Live Monte Carlo Console + 7-Column Sankey Bracket)**: Docked Monte Carlo mixing console (3 Bills power/HFA faders, dynamic top-5 High-Leverage Games with `CLINCH` trigger badge, 5 rival temperature pills, plus one-click **LOO Brier `0.1679` Calibration & Auto-Sync Audit** sheet) placed **side-by-side** with the full 7-column cubic-Bezier Sankey probability-ribbon bracket and **Road Through Orchard Park** strip in one zero-scroll viewport—complete with FLIP-animated authentic 14-team NFL Divisional re-seeding and automatic playoff round locking.
4. **Lens 04 — `FILM` (Dedicated Verified Screening Room)**: Full-viewport light-mode editorial theater showcasing **42 verified 2026 YouTube videos** across **17 Featured Reels** (headlined by all 8 verified Christmas Day `@BuffaloBills` clips: `5:01` Official Full Game Highlights, `2:18` Locker Room Victory Speech, Allen, Brady, DJ Moore, Shakir, Dawkins, and Chubb) and all 15 completed games via a zero-request-on-load `youtube-nocookie.com` click-to-play privacy facade with automatic iframe teardown.
5. **Lens 05 — `LAB` (Orchard Park Physics Bench, Wind Tunnel & Live 2026 Dossier)**: Full-scale interactive workbench switching cleanly (single active RAF loop) between the **2D Rigid-Body Bills Mafia Folding-Table Sandbox** and Populous's **West → East Lake Erie Wind-Tunnel & Snow-Melt Cutaway** (`0–45 mph` wind slider + snowfall toggle), paired side-by-side with the live auto-synced **2026 Roster** (Josh Allen `3,668` pass yds / `39` total TD, James Cook III `1,497` rush yds `#1 NFL`, Terrel Bernard `101` tackles), **New Highmark Specs**, and **SoFi LXI & Legacy** dossier.

## Keyboard Choreography

| Key | Action |
|---|---|
| `1` – `5` | Instant switch to `STADIUM`, `FIELD` (Recap / War Room), `BRACKET`, `FILM`, or `LAB` |
| `0` or `` ` `` | Toggle **Mission-Control Spatial Overview** (5-world live bento atlas + `AUTO-SYNC` badge) |
| `⌘K` / `Ctrl+K` / `/` | Open **Spatial Command Palette** (75+ dynamic War Room, clinch watch, ballistics, playbook, lens, pin, week, player & film actions) |
| `[` / `]` | Cycle previous / next spatial lens |
| `←` / `→` | Contextual step (3D modes in Stadium, Weeks 1–22 in Field, Reels in Film, Bench toggle in Lab) |
| `Esc` | Layered dismiss (Command Palette → Editorial Sheet → 3D Pin Card → Mission Control) |

## Local Preview

Because `index.html` is 100% self-contained with zero build steps or external CDNs, open or serve it directly:

```bash
# Option 1: Open directly in your browser
open index.html

# Option 2: Serve locally with Python
python3 -m http.server 8000
# Then visit http://localhost:8000

# Option 3: Serve locally with Node
npx serve .
```

## Deploy to Netlify

### One-Click Deploy
Click the **Deploy to Netlify** button at the top of this README to clone and deploy directly to your Netlify account.

### Netlify CLI
```bash
npm install -g netlify-cli
netlify login
netlify deploy --prod --dir=.
```

`netlify.toml` is pre-configured with `publish = "."`, strict zero-external-origin CSP & security headers, and instant revalidation caching for `index.html`.
