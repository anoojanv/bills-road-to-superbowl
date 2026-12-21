# Buffalo Bills — Road to Super Bowl LXI Tracker & Playoff Bracket

[![Deploy to Netlify](https://www.netlify.com/img/deploy/button.svg)](https://app.netlify.com/start/deploy?repository=https://github.com/anoojanv/bills-road-to-superbowl)

An interactive, broadcast-grade, 100% self-contained single-file web application tracking the **2026 Buffalo Bills** through the inaugural season of New Highmark Stadium on the road to **Super Bowl LXI** (February 2027).

Built with zero external dependencies—pure semantic HTML, Vanilla CSS, custom inline vector SVGs, Canvas 2D atmospheric rendering, Web Audio API synthesized stadium audio, and a custom spring/scroll motion engine—so it works seamlessly offline, locally, or deployed to any static host.

## Feature Highlights

- **Cinematic Broadcast Hero ("THE CHARGE TO LXI")**: Real-time Canvas 2D Orchard Park floodlight and Lake-Effect Snow atmosphere (toggleable between *Clear Night* and *Lake-Effect Blizzard*), inline SVG Charging Buffalo telemetry crest, animated Road-to-LXI progress arc, live Super Bowl LXI countdown timer, and instant clinch/seed HUD.
- **Drillable 21-Week Field Highway & Film Room Drawer**: Interactive yard-line timeline spanning Weeks 1–18 plus Wild Card, Divisional, AFC Championship, and Super Bowl LXI. Click any week to open the slide-over **Film Room Game Drawer** with quarter-by-quarter splits, animated SVG win-probability curve, key leaders/notes, weather badge, and live **Simulate W/L** toggles for upcoming games that recalculate record, AFC East standings, and playoff seed in real time.
- **Interactive 14-Team NFL Playoff Bracket (Authentic Re-Seeding)**: Complete AFC & NFC bracket to Super Bowl LXI with glowing animated SVG route paths and true NFL re-seeding rules (lowest remaining seed visits the #1 seed in the Divisional Round). Click teams to advance winners, inspect any matchup in the **Matchup Intelligence Drawer**, use the *Fast-Forward Bills Championship Run* preset, and unlock the **Lombardi Trophy & Bills Mafia Folding Table Celebration** when Buffalo wins Super Bowl LXI.
- **AFC Playoff & #1 Seed Scenario Lab**: Flip remaining Buffalo and AFC rival outcomes to watch Buffalo's playoff seed, division clinch meter, and home-field advantage probability animate live.
- **Bills Command Roster & Franchise Redemption Archive**: Filterable Offense / Defense / Special Teams tactical deck with drillable player dossiers, alongside an interactive franchise timeline from Super Bowls XXV–XXVIII and the Josh Allen era to New Highmark Stadium (2026) and Super Bowl LXI.
- **Audio & Accessibility Controls**: Optional Web Audio API synthesized stadium horn and crowd swell (off by default), live Weather Mode toggle, keyboard navigation, and full `prefers-reduced-motion` support.

## Local Preview

Because `index.html` is 100% self-contained with zero build steps or external CDNs, you can preview it immediately:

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

`netlify.toml` is pre-configured with `publish = "."`, strict CSP/security headers tailored for the self-contained bundle, and instant revalidation caching for `index.html`.
