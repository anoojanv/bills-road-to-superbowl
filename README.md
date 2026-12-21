# Buffalo Bills — Road to Super Bowl LXI (Interactive Monograph)

[![Deploy to Netlify](https://www.netlify.com/img/deploy/button.svg)](https://app.netlify.com/start/deploy?repository=https://github.com/anoojanv/bills-road-to-superbowl)

A gallery-grade, **light-mode**, 100% self-contained single-file interactive monograph tracking the **2026 Buffalo Bills** (12–2, AFC East Champions) through the inaugural season of New Highmark Stadium on the road to **Super Bowl LXI** (SoFi Stadium, February 14, 2027).

Built with zero external dependencies—pure Vanilla HTML/CSS/JS, custom 3D Canvas 2D rendering, dynamic Sankey SVG probability ribbons, 2D rigid-body physics, synthesized Web Audio micro-sounds, and a real in-browser Monte Carlo NFL simulation engine (`2,500` full 32-team seasons + re-seeded playoffs in `~12 ms`).

## Signature Interactive Centerpieces

1. **Interactive 3D Highmark Field Topography & Lake-Effect Wind Sculpture**: Pure Canvas 2D 3D perspective sculpture plotting Weeks 1–18 cumulative margin ridges + Brushed Gold `LXI` monument on bright architectural paper. Drag to orbit with inertia, deflect live Lake-Effect airflow streamlines with your pointer, scroll to elevate the camera, and click to launch a parabolic 3D spiral pass arc. Paired with a live **Next-Game Christmas Day Leverage Strip** (`@ DEN · ±53.7% #1 Seed swing`).
2. **The Tactile Yard-Line Chronograph**: Precision linear vernier timeline across all 22 season & postseason milestones with cumulative margin sparkline, pointer-capture dragging, mechanical Web Audio detents, inline upcoming-game simulation switches, and a whisper-clean slide-over **Game Film Sheet**.
3. **Live Monte Carlo Odds Lab & Dynamic Sankey Probability-Ribbon Playoff Bracket**: Hydrated from a verified **20,000-trial** baseline (Bills `#1 Seed 74.2%`, `Super Bowl LXI Win 23.1%`, Leave-One-Game-Out Brier `0.1752`) and wired to a live in-browser simulation engine. Flip remaining high-leverage games, tune Offense/Defense/Home-Field micro-faders, or toggle rival `COLD/BASE/HOT` pills to watch cubic-Bezier SVG ribbon widths resize live alongside authentic **FLIP-animated NFL Divisional re-seeding**, Matchup Scout sheets, and a collapsible Model Calibration & Methodology audit.
4. **Orchard Park Archive & 2D Rigid-Body Bills Mafia Physics Sandbox**: A 3-tab editorial ledger (`2026 Roster`, `New Highmark Stadium`, `SoFi LXI & Legacy`) paired with a drafting-paper 2D rigid-body folding-table smash & blizzard wind-tunnel sandbox with slingshot parabola drag-to-launch, center-hinge fracture, bouncing legs, and flutter confetti.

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
