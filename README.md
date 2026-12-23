# Buffalo Bills — Road to Super Bowl LXI (`FIELD OS` Spatial Studio)

[![Deploy to Netlify](https://www.netlify.com/img/deploy/button.svg)](https://app.netlify.com/start/deploy?repository=https://github.com/anoojanv/bills-road-to-superbowl)

A **light-mode**, zero-scroll, 100% self-contained single-file **Spatial Studio** (`FIELD OS`) tracking the **2026 Buffalo Bills** (12–2, AFC East Champions) through the inaugural season of New Highmark Stadium on the road to **Super Bowl LXI** (SoFi Stadium, February 14, 2027).

Built with zero external dependencies—pure Vanilla HTML/CSS/JS, custom 3D Canvas 2D rendering, dynamic Sankey SVG probability ribbons, 2D rigid-body physics, synthesized Web Audio micro-sounds, and a live in-browser Monte Carlo NFL simulation engine (`2,500` full 32-team seasons + authentic Divisional re-seeding in `~12.8 ms`), all unified inside a single-viewport spatial architecture with **zero cold-load external requests**.

## 5 Spatial Worlds + Hardware Spatial Navigation

Switch instantaneously across all 5 full-viewport worlds via the **Morphing Yard-Line Hardware Dock**, keyboard shortcuts (`1`–`5`, `[` / `]`), **Mission-Control Spatial Overview** (`0` / `` ` ``), or **Instant Command Palette** (`⌘K` / `Ctrl+K` / `/`):

1. **Lens 01 — `STADIUM` (Full-Bleed 5-Mode 3D New Highmark Stadium)**: Pure Canvas 2D depth-sorted 3D maquette of Populous's $2.1B New Highmark Stadium filling `100%` of the desktop Alpine Snow-Paper canvas (`#F7F8FC`). Auto-cycles smoothly across **5 live 3D modes** (`Architectural`, `X-Ray Bowl`, `Aerodynamics`, `Gameday Pulse`, and `Snow Blizzard`) controlled from the bottom Dynamic Lip, with 360° inertial orbit, **5 clickable architectural pins**, click-turf 3D spiral launches, monumental live Monte Carlo odds (`74.2% #1 Seed`, `23.1% Win Super Bowl LXI`), and an integrated Christmas Day Week 16 (`@ DEN · ±53.7 pts`) outcome flip slip.
2. **Lens 02 — `FIELD` (100-Yard Spatial Season Highway)**: Precision vernier margin-sparkline scrubber across all 22 season and postseason milestones paired with a **3-card spatial perspective deck** (clickable Previous/Next ghost cards flanking the focused game spotlight), New Highmark home-game badges, inline Week 16–18 simulation switches, wheel/drag/arrow scrubbing, and a slide-over **Game Film & Box Score Sheet**.
3. **Lens 03 — `BRACKET` (Live Monte Carlo Console + 7-Column Sankey Bracket)**: Docked Teenage-Engineering-inspired Monte Carlo mixing console (3 Bills power/HFA faders, 5 high-leverage game flips, 5 rival temperature pills, plus one-click **LOO Brier `0.1752` Calibration Audit** sheet) placed **side-by-side** with the full 7-column cubic-Bezier Sankey probability-ribbon bracket and **Road Through Orchard Park** strip in one zero-scroll viewport—complete with FLIP-animated authentic 14-team NFL Divisional re-seeding.
4. **Lens 04 — `FILM` (Dedicated Verified Screening Room)**: Full-viewport light-mode editorial theater showcasing all **33 verified 2026 YouTube videos** across 8 Featured Reels and all 14 completed games via a zero-request-on-load `youtube-nocookie.com` click-to-play privacy facade with automatic iframe teardown whenever switching clips or lenses.
5. **Lens 05 — `LAB` (Orchard Park Physics Bench, Wind Tunnel & 2026 Dossier)**: Full-scale interactive workbench switching cleanly (single active RAF loop) between the **2D Rigid-Body Bills Mafia Folding-Table Sandbox** and Populous's **West → East Lake Erie Wind-Tunnel & Snow-Melt Cutaway** (`0–45 mph` wind slider + snowfall toggle), paired side-by-side with the **2026 Roster**, **New Highmark Specs**, and **SoFi LXI & Legacy** dossier.

## Keyboard Choreography

| Key | Action |
|---|---|
| `1` – `5` | Instant switch to `STADIUM`, `FIELD`, `BRACKET`, `FILM`, or `LAB` |
| `0` or `` ` `` | Toggle **Mission-Control Spatial Overview** (5-world live bento atlas) |
| `⌘K` / `Ctrl+K` / `/` | Open **Spatial Command Palette** (66 indexed lenses, 3D modes, pins, weeks, players, films & scenarios) |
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
