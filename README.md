# Buffalo Bills — Road to Super Bowl LXI (Interactive Monograph)

[![Deploy to Netlify](https://www.netlify.com/img/deploy/button.svg)](https://app.netlify.com/start/deploy?repository=https://github.com/anoojanv/bills-road-to-superbowl)

A gallery-grade, **light-mode**, 100% self-contained single-file interactive monograph tracking the **2026 Buffalo Bills** (12–2, AFC East Champions) through the inaugural season of New Highmark Stadium on the road to **Super Bowl LXI** (SoFi Stadium, February 14, 2027).

Built with zero external dependencies—pure Vanilla HTML/CSS/JS, custom 3D Canvas 2D rendering, dynamic Sankey SVG probability ribbons, 2D rigid-body physics, synthesized Web Audio micro-sounds, and a real in-browser Monte Carlo NFL simulation engine (`2,500` full 32-team seasons + re-seeded playoffs in `~12 ms`).

## Signature Interactive Centerpieces

1. **Iconic Frameless 3D Architectural New Highmark Stadium**: Pure Canvas 2D depth-sorted 3D architectural maquette of Populous's $2.1B New Highmark Stadium floating borderless on `#F7F8FC` Alpine Snow-Paper. Features the undulating asymmetrical 64% cantilevered canopy, 48 radial trusses, iron-spot brick base, 4,400 buffalo-perforated wind-screen panels, Kleinhans-inspired colonnade fins, 3-tier stacked bowl, heated emerald Kentucky bluegrass field with `BUFFALO`/`BILLS` endzones, midfield charging buffalo, 3D yellow goalposts, live 360° telemetry ribbon, and Family Circle Plaza's 3 polygonal bison sculptures. Switch seamlessly between **3 Architectural Lenses** (`ARCHITECTURAL`, `X-RAY BOWL` with exploded canopy & 3D season/Lombardi drive arcs, and `AERODYNAMICS` with 68 live CFD Lake Erie streamlines + hydronic snow-melt roof ring), orbit 360° with inertia, inspect **5 clickable architectural pins**, or click the field to launch a 3D spiral pass. Paired with the live **Next-Game Christmas Day Leverage Strip** (`@ DEN · ±53.7% #1 Seed swing`).
2. **The Tactile Yard-Line Chronograph (Stadium-Synced & Film-Linked)**: Precision linear vernier timeline across all 22 season & postseason milestones with cumulative margin sparkline, Royal New Highmark home-game micro-markers, an inline **Architectural Venue Bar** (`AT NEW HIGHMARK STADIUM` with Populous canopy silhouette, `Inspect in 3D ↑` jump, `FILM` duration pill, and one-click `Watch Highlights ▶` launch), pointer-capture dragging, mechanical Web Audio detents, inline upcoming-game simulation switches, and a whisper-clean slide-over **Game Film Sheet** with verified 2026 highlights.
3. **Live Monte Carlo Odds Lab, "Road Through Orchard Park" Strip & Dynamic Sankey Bracket**: Hydrated from a verified **20,000-trial** baseline (Bills `#1 Seed 74.2%`, `Super Bowl LXI Win 23.1%`, Leave-One-Game-Out Brier `0.1752`) and wired to a live in-browser simulation engine. Includes a live **"Road Through Orchard Park" Home-Field Architectural Strip** dynamically tracking Buffalo's projected seed, HFA pts, and lit Orchard Park playoff rounds (`WC → DIV → AFCCG → LXI`) directly above the cubic-Bezier Sankey probability-ribbon bracket with **FLIP-animated NFL Divisional re-seeding**, Matchup Scout sheets, and a collapsible Model Calibration & Methodology audit.
4. **Orchard Park Archive, Verified YouTube Film Vault & 2D Rigid-Body Physics Sandbox**: A 4-tab editorial ledger (`2026 Roster`, interactive West→East **New Highmark Wind-Tunnel & Snow-Melt Cross-Section** with live `0–45 mph` Lake Erie wind slider & Lake-Effect Snowfall toggle, `SoFi LXI & Legacy`, and the **Film Vault** with 33 verified 2026 videos across 8 Featured Reels and all 14 completed games via a zero-request-on-load `youtube-nocookie.com` click-to-play privacy facade and smart external-playback handling for `@NFL` highlights) paired with a drafting-paper 2D rigid-body folding-table smash & blizzard wind-tunnel sandbox.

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
