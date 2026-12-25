# Buffalo Bills — Road to Super Bowl LXI (`FIELD OS` v7 Christmas Gameday War Room)

[![Deploy to Netlify](https://www.netlify.com/img/deploy/button.svg)](https://app.netlify.com/start/deploy?repository=https://github.com/anoojanv/bills-road-to-superbowl)

A **light-mode**, zero-scroll, 100% self-contained single-file **Spatial Studio** (`FIELD OS`) tracking the **2026 Buffalo Bills** (12–2, AFC East Champions) through the inaugural season of New Highmark Stadium on the road to **Super Bowl LXI** (SoFi Stadium, February 14, 2027) — upgraded for **Christmas Day Week 16 at Denver** (Dec 25, 2026 · 4:30 PM ET on Netflix).

Built with zero external dependencies—pure Vanilla HTML/CSS/JS, custom 3D Canvas 2D rendering, RK2 Mile High aerodynamic ballistics, animated All-22 turf playbooks, dynamic Sankey SVG probability ribbons, 2D rigid-body physics, synthesized Web Audio micro-sounds, and a live in-browser Monte Carlo NFL simulation engine (`2,500` full 32-team seasons + authentic Divisional re-seeding in `~11.7 ms`, calibrated to **LOO Brier `0.1669`**), all unified inside a single-viewport spatial architecture with **zero cold-load external requests**.

## 5 Spatial Worlds + Hardware Spatial Navigation

Switch instantaneously across all 5 full-viewport worlds via the **Morphing Yard-Line Hardware Dock**, keyboard shortcuts (`1`–`5`, `[` / `]`), **Mission-Control Spatial Overview** (`0` / `` ` ``), or **Instant Command Palette** (`⌘K` / `Ctrl+K` / `/`):

1. **Lens 01 — `STADIUM` (Full-Bleed 5-Mode 3D New Highmark Stadium + Live Kickoff Launch Slip)**: Pure Canvas 2D depth-sorted 3D maquette of Populous's $2.1B New Highmark Stadium filling `100%` of the desktop Alpine Snow-Paper canvas (`#F7F8FC`). Auto-cycles across **5 live 3D modes** (`Architectural`, `X-Ray Bowl`, `Aerodynamics`, `Gameday Pulse`, and `Snow Blizzard`), with 360° inertial orbit, **5 clickable architectural pins**, live Christmas #1-seed stakes HD video boards, monumental verified Monte Carlo odds (`76.0% #1 Seed`, `24.2% Win Super Bowl LXI`), a persistent zero-RAF **Live Kickoff Countdown Clock** (`PREGAME → KICKOFF LIVE → POSTGAME`), and an integrated Christmas Day launch slip (`BUF -3 · O/U 52.5`, `5,280 FT · 53°F`, `ROUSSEAU: Q`, `±53.3 pts` swing, and one-click **`War Room →`** warp).
2. **Lens 02 — `FIELD` (Mile High Christmas Gameday War Room + 100-Yard Season Highway)**: Opens directly onto the **Week 16 `@ DEN` Gameday War Room**, pairing a pure-Canvas-2D **5,280 ft vs. 600 ft RK2 Ballistics Simulator** (draggable launch reticle, Allen deep pass & Bass 60-yd FG altitude boost, 4-state Denver wind cycle) and **3 Animated All-22 X's & O's Playbook Chalkboards** (`Blitz Beater`, `Cook Wide-Zone`, `Leonhard 3–4 Homecoming`) with a **4-Preset Christmas Game-Script Simulator**, CRN leverage bars, verified Dec 24 official BUF vs. DEN injury availability, and seamless scrubbing across all **22 season & postseason milestones** (with slide-over box scores and the Dec 24 Christmas Showdown Trailer).
3. **Lens 03 — `BRACKET` (Live Monte Carlo Console + 7-Column Sankey Bracket)**: Docked Teenage-Engineering-inspired Monte Carlo mixing console (3 Bills power/HFA faders, 5 high-leverage game flips, 5 rival temperature pills, plus one-click **LOO Brier `0.1669` Calibration Audit** sheet) placed **side-by-side** with the full 7-column cubic-Bezier Sankey probability-ribbon bracket and **Road Through Orchard Park** strip in one zero-scroll viewport—complete with FLIP-animated authentic 14-team NFL Divisional re-seeding (incorporating Week 15 SNF DET 27 @ MIN 24, MNF NE 23 @ KC 20, and Week 16 TNF HOU 17 @ PHI 13).
4. **Lens 04 — `FILM` (Dedicated Verified Screening Room)**: Full-viewport light-mode editorial theater showcasing all **35 verified 2026 YouTube videos** across **9 Featured Reels** (headlined by the official Dec 24 `@BuffaloBills` Christmas Showdown Trailer) and all 14 completed games via a zero-request-on-load `youtube-nocookie.com` click-to-play privacy facade with automatic iframe teardown whenever switching clips or lenses.
5. **Lens 05 — `LAB` (Orchard Park Physics Bench, Wind Tunnel & 2026 Dossier)**: Full-scale interactive workbench switching cleanly (single active RAF loop) between the **2D Rigid-Body Bills Mafia Folding-Table Sandbox** and Populous's **West → East Lake Erie Wind-Tunnel & Snow-Melt Cutaway** (`0–45 mph` wind slider + snowfall toggle), paired side-by-side with the **2026 Roster**, **New Highmark Specs**, and **SoFi LXI & Legacy** dossier.

## Keyboard Choreography

| Key | Action |
|---|---|
| `1` – `5` | Instant switch to `STADIUM`, `FIELD` (War Room), `BRACKET`, `FILM`, or `LAB` |
| `0` or `` ` `` | Toggle **Mission-Control Spatial Overview** (5-world live bento atlas) |
| `⌘K` / `Ctrl+K` / `/` | Open **Spatial Command Palette** (75+ indexed War Room, ballistics, playbook, lens, pin, week, player & film actions) |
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
