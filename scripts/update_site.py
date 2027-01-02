#!/usr/bin/env python3
"""
Buffalo Bills Road to Super Bowl LXI — Zero-Dependency Automated Post-Game Updater
===================================================================================
Production auto-updater for `index.html` powered 100% by Python 3.11+ standard
library (ZERO third-party pip packages required).

Capabilities:
  1. Live ESPN Public NFL API Ingestion (with retries, timeouts & schema guards):
     - Regular Season Weeks 1..18 (all 272 games)
     - Postseason Weeks 1..5 (Wild Card, Divisional, Conf Championships, Super Bowl LXI)
     - Official NFL Conference Standings (sorted strictly by numeric `playoffSeed`)
     - Detailed Buffalo Bills Game Summaries (Q-by-Q linescores, box scores,
       top performers, recap headlines, downsampled win-probability curves)
     - Live Bills Team & Athlete Cumulative Season Stats (preserving curated notes)
  2. Embedded 20,000-Trial Quantitative Monte Carlo Engine:
     - Iterative Simple Rating System (SRS = MoV + SoS) from all completed games
     - Transparent 45% shrunk SRS + 30% Pythagorean + 25% Smoothed Record ratings
     - Full remaining regular-season simulation + authentic 14-team re-seeded NFL
       Playoffs (seamless live playoff continuation locking completed round winners!)
     - Paired CRN (Common Random Numbers) leverage table for top pivotal games
     - Dynamic N-game Leave-One-Game-Out (LOO) Brier & LogLoss calibration
     - Exact deterministic AFC #1 Seed magic number & clinch-trigger detection
  3. Atomic Sentinel-Marker Injection & Built-In Safety Validator:
     - Updates 3 cleanly delimited JSON blocks in `index.html`:
         /* AUTO_UPDATE:BILLS_DATA_START */       ... /* AUTO_UPDATE:BILLS_DATA_END */
         /* AUTO_UPDATE:SIM_VERIFIED_START */     ... /* AUTO_UPDATE:SIM_VERIFIED_END */
         /* AUTO_UPDATE:SIM_ENGINE_STATE_START */ ... /* AUTO_UPDATE:SIM_ENGINE_STATE_END */
     - Preserves all curated editorial copy, verified video vaults, stadium specs,
       and franchise history while refreshing live scores, standings, stats & odds.
     - Validates JSON integrity, 32-team invariants, probability sum bounds,
       `node --check` on every `<script>` block, and zero local-path/CSP leaks
       before atomically replacing `index.html`.
     - Canonical diffing ensures idempotent runs (exits cleanly with `NO_CHANGES`
       when no game result or probability changed).

Usage:
  python3 scripts/update_site.py [--dry-run] [--force] [--verify-only]
                                 [--from-snapshot PATH] [--save-snapshot PATH]
                                 [--index PATH] [--trials 20000]
"""

from __future__ import annotations

import argparse
import copy
import datetime as dt
import hashlib
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Version & Sentinel Markers
# ---------------------------------------------------------------------------
UPDATER_VERSION = "3.0.0"
SEASON_YEAR = 2026

MARKERS = {
    "data": (
        "/* AUTO_UPDATE:BILLS_DATA_START */",
        "/* AUTO_UPDATE:BILLS_DATA_END */",
        "window.__BILLS_DATA__",
    ),
    "sim": (
        "/* AUTO_UPDATE:SIM_VERIFIED_START */",
        "/* AUTO_UPDATE:SIM_VERIFIED_END */",
        "window.__BILLS_SIM_VERIFIED__",
    ),
    "engine": (
        "/* AUTO_UPDATE:SIM_ENGINE_STATE_START */",
        "/* AUTO_UPDATE:SIM_ENGINE_STATE_END */",
        "window.__BILLS_SIM_ENGINE_STATE__",
    ),
}

# ---------------------------------------------------------------------------
# Model Parameters (1:1 Parity with bills_sim_wk16.py & window.BillsSimEngine)
# ---------------------------------------------------------------------------
DEFAULT_TRIALS = 20_000
LEVERAGE_TRIALS = 10_000
SENSITIVITY_TRIALS = 5_000

HFA_PTS = 2.2
ELO_PER_PT = 25.0
LOGISTIC_SCALE_PTS = 400.0 / (ELO_PER_PT * math.log(10.0))  # 6.9487117
PYTH_EXP = 2.37
RECORD_PRIOR_GAMES = 3.0
SRS_SHRINKAGE = 0.90
W_SRS = 0.45
W_PYTH = 0.30
W_REC = 0.25

# ---------------------------------------------------------------------------
# Canonical 32-Team NFL Registry (Strictly Ordered by Division for O(1) Seeding)
# Index Layout:
#   0..3   AFC East   |  4..7   AFC North  |  8..11  AFC South  | 12..15 AFC West
#   16..19 NFC East   | 20..23  NFC North  | 24..27  NFC South  | 28..31 NFC West
# ---------------------------------------------------------------------------
CANONICAL_TEAMS: List[Tuple[str, str, str, str, str, str, int, int, str, str, str]] = [
    # abbr, name, city, nickname, conf, div, confIdx, divIdx, primary, secondary, defaultQb
    ("BUF", "Buffalo Bills",         "Buffalo",       "Bills",       "AFC", "AFC East",  0, 0, "#00338D", "#C60C30", "Josh Allen"),
    ("NE",  "New England Patriots",  "New England",   "Patriots",    "AFC", "AFC East",  0, 0, "#002244", "#C60C30", "Drake Maye"),
    ("NYJ", "New York Jets",         "New York",      "Jets",        "AFC", "AFC East",  0, 0, "#125740", "#000000", "Jets QB"),
    ("MIA", "Miami Dolphins",        "Miami",         "Dolphins",    "AFC", "AFC East",  0, 0, "#008E97", "#FC4C02", "Malik Willis"),
    ("CIN", "Cincinnati Bengals",    "Cincinnati",    "Bengals",     "AFC", "AFC North", 0, 1, "#FB4F14", "#000000", "Joe Burrow"),
    ("PIT", "Pittsburgh Steelers",   "Pittsburgh",    "Steelers",    "AFC", "AFC North", 0, 1, "#FFB612", "#101820", "Steelers QB"),
    ("CLE", "Cleveland Browns",      "Cleveland",     "Browns",      "AFC", "AFC North", 0, 1, "#311D00", "#FF3C00", "Browns QB"),
    ("BAL", "Baltimore Ravens",      "Baltimore",     "Ravens",      "AFC", "AFC North", 0, 1, "#241773", "#9E7C0C", "Lamar Jackson"),
    ("JAX", "Jacksonville Jaguars",  "Jacksonville",  "Jaguars",     "AFC", "AFC South", 0, 2, "#006778", "#D7A22A", "Trevor Lawrence / Quinn Ewers"),
    ("HOU", "Houston Texans",        "Houston",       "Texans",      "AFC", "AFC South", 0, 2, "#03202F", "#A71930", "C.J. Stroud"),
    ("IND", "Indianapolis Colts",    "Indianapolis",  "Colts",       "AFC", "AFC South", 0, 2, "#002C5F", "#A2AAAD", "Colts QB"),
    ("TEN", "Tennessee Titans",      "Tennessee",     "Titans",      "AFC", "AFC South", 0, 2, "#0C2340", "#4B92DB", "Titans QB"),
    ("DEN", "Denver Broncos",        "Denver",        "Broncos",     "AFC", "AFC West",  0, 3, "#FB4F14", "#002244", "Bo Nix"),
    ("KC",  "Kansas City Chiefs",    "Kansas City",   "Chiefs",      "AFC", "AFC West",  0, 3, "#E31837", "#FFB81C", "Patrick Mahomes"),
    ("LV",  "Las Vegas Raiders",     "Las Vegas",     "Raiders",     "AFC", "AFC West",  0, 3, "#000000", "#A5ACAF", "Raiders QB"),
    ("LAC", "Los Angeles Chargers",  "Los Angeles",   "Chargers",    "AFC", "AFC West",  0, 3, "#0080C6", "#FFC20E", "Justin Herbert"),
    ("NYG", "New York Giants",       "New York",      "Giants",      "NFC", "NFC East",  1, 4, "#0B2265", "#A71930", "J.J. McCarthy"),
    ("WAS", "Washington Commanders", "Washington",    "Commanders",  "NFC", "NFC East",  1, 4, "#5A1414", "#FFB612", "Jayden Daniels"),
    ("DAL", "Dallas Cowboys",        "Dallas",        "Cowboys",     "NFC", "NFC East",  1, 4, "#003594", "#869397", "Dak Prescott"),
    ("PHI", "Philadelphia Eagles",   "Philadelphia",  "Eagles",      "NFC", "NFC East",  1, 4, "#004C54", "#A5ACAF", "Jalen Hurts"),
    ("CHI", "Chicago Bears",         "Chicago",       "Bears",       "NFC", "NFC North", 1, 5, "#0B162A", "#C83803", "Caleb Williams"),
    ("DET", "Detroit Lions",         "Detroit",       "Lions",       "NFC", "NFC North", 1, 5, "#0076B6", "#B0B7BC", "Jared Goff"),
    ("MIN", "Minnesota Vikings",     "Minnesota",     "Vikings",     "NFC", "NFC North", 1, 5, "#4F2683", "#FFC62F", "Kirk Cousins"),
    ("GB",  "Green Bay Packers",     "Green Bay",     "Packers",     "NFC", "NFC North", 1, 5, "#203731", "#FFB612", "Jordan Love"),
    ("CAR", "Carolina Panthers",     "Carolina",      "Panthers",    "NFC", "NFC South", 1, 6, "#0085CA", "#101820", "Panthers QB"),
    ("TB",  "Tampa Bay Buccaneers",  "Tampa Bay",     "Buccaneers",  "NFC", "NFC South", 1, 6, "#D50A0A", "#34302B", "Baker Mayfield"),
    ("ATL", "Atlanta Falcons",       "Atlanta",       "Falcons",     "NFC", "NFC South", 1, 6, "#A71930", "#000000", "Falcons QB"),
    ("NO",  "New Orleans Saints",    "New Orleans",   "Saints",      "NFC", "NFC South", 1, 6, "#D3BC8D", "#101820", "Saints QB"),
    ("SF",  "San Francisco 49ers",   "San Francisco", "49ers",       "NFC", "NFC West",  1, 7, "#AA0000", "#B3995D", "Brock Purdy"),
    ("SEA", "Seattle Seahawks",      "Seattle",       "Seahawks",    "NFC", "NFC West",  1, 7, "#002244", "#69BE28", "Sam Darnold"),
    ("LAR", "Los Angeles Rams",      "Los Angeles",   "Rams",        "NFC", "NFC West",  1, 7, "#003594", "#FFA300", "Matthew Stafford"),
    ("ARI", "Arizona Cardinals",     "Arizona",       "Cardinals",   "NFC", "NFC West",  1, 7, "#97233F", "#000000", "Cardinals QB"),
]

TEAM_META: Dict[str, Dict[str, Any]] = {}
ABBR_TO_ID: Dict[str, int] = {}
ID_TO_ABBR: List[str] = []
for _idx, _row in enumerate(CANONICAL_TEAMS):
    _ab = _row[0]
    ABBR_TO_ID[_ab] = _idx
    ID_TO_ABBR.append(_ab)
    TEAM_META[_ab] = {
        "id": _idx,
        "abbr": _ab,
        "name": _row[1],
        "city": _row[2],
        "nickname": _row[3],
        "conference": _row[4],
        "division": _row[5],
        "confIdx": _row[6],
        "divIdx": _row[7],
        "primaryColor": _row[8],
        "secondaryColor": _row[9],
        "qb": _row[10],
    }

BUF_ID = ABBR_TO_ID["BUF"]
N_TEAMS = len(CANONICAL_TEAMS)  # 32

ABBR_NORMALIZE: Dict[str, str] = {
    "WSH": "WAS",
    "LA": "LAR",
    "JAC": "JAX",
    "OAK": "LV",
    "SD": "LAC",
    "STL": "LAR",
}

# Verified ESPN Athlete IDs for live Bills roster stat refreshes
BILLS_ATHLETE_ESPN_IDS: Dict[str, str] = {
    "Josh Allen": "3918298",
    "James Cook": "4379399",
    "James Cook III": "4379399",
    "Khalil Shakir": "4373678",
    "D.J. Moore": "3915416",
    "DJ Moore": "3915416",
    "Dalton Kincaid": "4385690",
    "Keon Coleman": "4635008",
    "Greg Rousseau": "4362506",
    "Terrel Bernard": "4259166",
    "Dorian Williams": "4568624",
    "Cole Bishop": "4676004",
    "Davison Igbinosun": "4832035",
    "T.J. Parker": "4870886",
    "TJ Parker": "4870886",
    "Christian Benford": "4379778",
    "Ed Oliver": "4039303",
    "Deone Walker": "4831989",
    "Damar Hamlin": "4036060",
    "Bradley Chubb": "3116733",
    "Amani Hooker": "4036134",
    "Tyler Bass": "3917232",
    "Tommy Doman Jr.": "4682758",
    "Greg Dortch": "4037235",
}

ESPN_BASE = "https://site.api.espn.com/apis"
ESPN_CORE_BASE = "https://sports.core.api.espn.com/v2/sports/football/leagues/nfl"
HTTP_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) BillsAutoUpdater/3.0",
    "Accept": "application/json",
}

# Canonical static fallback schedule for Weeks 16-18 (used only for snapshot layering
# when a curated snapshot omits future Weeks 17-18 games)
WEEKS_16_18_SCHEDULE_FALLBACK = [
    (16, "HOU", "PHI", "2026-12-25T01:15Z", "Prime Video"),
    (16, "GB",  "CHI", "2026-12-25T18:00Z", "Netflix"),
    (16, "BUF", "DEN", "2026-12-25T21:30Z", "Netflix"),
    (16, "LAR", "SEA", "2026-12-26T01:15Z", "FOX"),
    (16, "CIN", "IND", "2026-12-26T21:30Z", "NFL Net"),
    (16, "WAS", "MIN", "2026-12-27T01:00Z", "NFL Net"),
    (16, "NE",  "NYJ", "2026-12-27T18:00Z", "CBS"),
    (16, "CAR", "PIT", "2026-12-27T18:00Z", "FOX"),
    (16, "TB",  "ATL", "2026-12-27T18:00Z", "CBS"),
    (16, "ARI", "NO",  "2026-12-27T18:00Z", "FOX"),
    (16, "CLE", "BAL", "2026-12-27T18:00Z", "CBS"),
    (16, "LAC", "MIA", "2026-12-27T18:00Z", "FOX"),
    (16, "TEN", "LV",  "2026-12-27T21:05Z", "FOX"),
    (16, "SF",  "KC",  "2026-12-27T21:25Z", "CBS"),
    (16, "JAX", "DAL", "2026-12-28T01:20Z", "NBC"),
    (16, "NYG", "DET", "2026-12-29T01:15Z", "ESPN/ABC"),
    (17, "BAL", "CIN", "2027-01-01T01:15Z", "Prime Video"),
    (17, "SEA", "CAR", "2027-01-03T18:00Z", "FOX"),
    (17, "DEN", "NE",  "2027-01-04T01:20Z", "NBC"),
    (17, "LAR", "TB",  "2027-01-03T18:00Z", "FOX"),
    (17, "NO",  "ATL", "2027-01-03T18:00Z", "FOX"),
    (17, "BUF", "MIA", "2027-01-03T18:00Z", "CBS"),
    (17, "IND", "CLE", "2027-01-03T18:00Z", "CBS"),
    (17, "WAS", "JAX", "2027-01-02T21:30Z", "NFL Net"),
    (17, "PIT", "TEN", "2027-01-03T18:00Z", "CBS"),
    (17, "MIN", "NYJ", "2027-01-03T18:00Z", "FOX"),
    (17, "KC",  "LAC", "2027-01-03T21:25Z", "CBS"),
    (17, "NYG", "DAL", "2027-01-03T21:25Z", "FOX"),
    (17, "LV",  "ARI", "2027-01-03T21:05Z", "CBS"),
    (17, "DET", "CHI", "2027-01-03T21:25Z", "FOX"),
    (17, "PHI", "SF",  "2027-01-03T21:25Z", "FOX"),
    (17, "HOU", "GB",  "2027-01-05T01:15Z", "ESPN/ABC"),
    (18, "SEA", "LAR", "2027-01-10T21:25Z", "TBD"),
    (18, "MIA", "NE",  "2027-01-10T18:00Z", "TBD"),
    (18, "SF",  "ARI", "2027-01-10T21:25Z", "TBD"),
    (18, "ATL", "CAR", "2027-01-10T18:00Z", "TBD"),
    (18, "CHI", "MIN", "2027-01-10T18:00Z", "TBD"),
    (18, "CLE", "CIN", "2027-01-10T18:00Z", "TBD"),
    (18, "TB",  "NO",  "2027-01-10T18:00Z", "TBD"),
    (18, "DET", "GB",  "2027-01-10T18:00Z", "TBD"),
    (18, "TEN", "HOU", "2027-01-10T18:00Z", "TBD"),
    (18, "NYJ", "BUF", "2027-01-10T18:00Z", "TBD"),
    (18, "JAX", "IND", "2027-01-10T18:00Z", "TBD"),
    (18, "PIT", "BAL", "2027-01-10T18:00Z", "TBD"),
    (18, "LAC", "DEN", "2027-01-10T21:25Z", "TBD"),
    (18, "LV",  "KC",  "2027-01-10T21:25Z", "TBD"),
    (18, "PHI", "NYG", "2027-01-10T18:00Z", "TBD"),
    (18, "DAL", "WAS", "2027-01-10T18:00Z", "TBD"),
]


class UpdaterError(RuntimeError):
    """Base error raised when ingestion or validation fails safely before writing."""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def norm_abbr(code: Optional[str]) -> str:
    if not code:
        return "TBD"
    up = str(code).strip().upper()
    return ABBR_NORMALIZE.get(up, up)


def is_canonical_team(code: Optional[str]) -> bool:
    return bool(code) and norm_abbr(code) in TEAM_META


def safe_int(val: Any, default: int = 0) -> int:
    if val is None:
        return default
    if isinstance(val, dict):
        val = val.get("value", val.get("displayValue", default))
    try:
        return int(round(float(str(val).replace(",", "").strip())))
    except (ValueError, TypeError):
        return default


def safe_float(val: Any, default: float = 0.0) -> float:
    if val is None:
        return default
    if isinstance(val, dict):
        val = val.get("value", val.get("displayValue", default))
    try:
        out = float(str(val).replace(",", "").replace("%", "").strip())
        if math.isnan(out) or math.isinf(out):
            return default
        return out
    except (ValueError, TypeError):
        return default


def parse_wlt(summary: str) -> Tuple[int, int, int]:
    """Parse '8-5-1' or '13-2' into (w, l, t)."""
    if not summary or summary == "-":
        return (0, 0, 0)
    parts = [p.strip() for p in str(summary).split("-") if p.strip().isdigit()]
    if len(parts) == 2:
        return (int(parts[0]), int(parts[1]), 0)
    if len(parts) >= 3:
        return (int(parts[0]), int(parts[1]), int(parts[2]))
    return (0, 0, 0)


def format_record(w: int, l: int, t: int = 0) -> str:
    return f"{w}-{l}" if t == 0 else f"{w}-{l}-{t}"


def parse_iso_utc(iso_str: Optional[str]) -> Optional[dt.datetime]:
    if not iso_str:
        return None
    s = iso_str.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        d = dt.datetime.fromisoformat(s)
        if d.tzinfo is None:
            d = d.replace(tzinfo=dt.timezone.utc)
        return d.astimezone(dt.timezone.utc)
    except ValueError:
        return None


def utc_to_et_parts(iso_str: Optional[str]) -> Tuple[str, str, str]:
    """Convert ISO UTC kickoff string to (YYYY-MM-DD, Day, 'H:MM PM') in US Eastern Time."""
    d_utc = parse_iso_utc(iso_str)
    if d_utc is None:
        return ("", "", "TBD")
    # Approximate US Eastern DST (2nd Sun Mar -> 1st Sun Nov = EDT UTC-4; else EST UTC-5)
    year = d_utc.year
    # Compute 2nd Sunday of March & 1st Sunday of November
    mar1 = dt.datetime(year, 3, 1, 7, 0, tzinfo=dt.timezone.utc)
    dst_start = mar1 + dt.timedelta(days=(6 - mar1.weekday()) % 7 + 7)
    nov1 = dt.datetime(year, 11, 1, 6, 0, tzinfo=dt.timezone.utc)
    dst_end = nov1 + dt.timedelta(days=(6 - nov1.weekday()) % 7)
    offset_hrs = -4 if dst_start <= d_utc < dst_end else -5
    d_et = d_utc + dt.timedelta(hours=offset_hrs)
    date_str = d_et.strftime("%Y-%m-%d")
    day_str = d_et.strftime("%a")
    # If ESPN uses midnight placeholder 05:00Z (12:00 AM ET) for TBD playoff slots
    if d_utc.hour == 5 and d_utc.minute == 0 and d_et.hour == 0 and d_et.minute == 0:
        time_str = "TBD"
    else:
        hr = d_et.hour % 12 or 12
        ampm = "AM" if d_et.hour < 12 else "PM"
        time_str = f"{hr}:{d_et.minute:02d} {ampm}"
    return (date_str, day_str, time_str)


def js_safe_json(obj: Any) -> str:
    """Serialize compact JSON that is 100% safe inside an HTML <script> tag."""
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    # Prevent </script> breakout and JS line-separator syntax errors
    return (
        raw.replace("</", "<\\/")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def http_get_json(url: str, retries: int = 3, timeout: float = 15.0) -> Any:
    """Fetch JSON over HTTPS with retries and exponential backoff."""
    last_err: Optional[Exception] = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HTTP_HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status != 200:
                    raise UpdaterError(f"HTTP {resp.status} for {url}")
                body = resp.read().decode("utf-8")
                return json.loads(body)
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError, OSError) as exc:
            last_err = exc
            if attempt + 1 < retries:
                time.sleep(0.8 * (2 ** attempt))
    raise UpdaterError(f"Failed to fetch {url} after {retries} attempts: {last_err}")


def classify_playoff_round(week_num: int, notes: List[str], event_name: str) -> Optional[str]:
    """
    Classify a seasontype=3 event into ('WC'|'DIV'|'CONF'|'SB') or None to skip
    (e.g. Pro Bowl Games). Handles both ESPN week=4 and week=5 Super Bowl layouts.
    """
    blob = " ".join(notes + [event_name]).lower()
    if "pro bowl" in blob:
        return None
    if "super bowl" in blob:
        return "SB"
    if "championship" in blob:
        return "CONF"
    if "divisional" in blob:
        return "DIV"
    if "wild card" in blob:
        return "WC"
    # Fallback by week number when notes are absent
    if week_num == 1:
        return "WC"
    if week_num == 2:
        return "DIV"
    if week_num == 3:
        return "CONF"
    if week_num in (4, 5):
        return "SB"
    return None


def round_display_name(round_code: str, conference: Optional[str] = None) -> str:
    if round_code == "WC":
        return f"{conference} Wild Card" if conference else "Wild Card Round"
    if round_code == "DIV":
        return f"{conference} Divisional" if conference else "Divisional Round"
    if round_code == "CONF":
        return f"{conference} Championship" if conference else "Conference Championship"
    if round_code == "SB":
        return "Super Bowl LXI"
    return round_code


# ---------------------------------------------------------------------------
# 1. Live ESPN Ingestion & Normalization
# ---------------------------------------------------------------------------
def parse_scoreboard_event(
    ev: Dict[str, Any],
    season_type: int,
    week_num: int,
) -> Optional[Dict[str, Any]]:
    comps = ev.get("competitions") or []
    if not comps:
        return None
    comp = comps[0]
    competitors = comp.get("competitors") or []
    if len(competitors) < 2:
        return None
    away_c = next((c for c in competitors if c.get("homeAway") == "away"), competitors[1])
    home_c = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0])

    away_ab = norm_abbr((away_c.get("team") or {}).get("abbreviation"))
    home_ab = norm_abbr((home_c.get("team") or {}).get("abbreviation"))

    notes = [n.get("headline", "") for n in (comp.get("notes") or []) if isinstance(n, dict)]
    ev_name = str(ev.get("name") or "")

    playoff_round = None
    playoff_conf = None
    if season_type == 3:
        if away_ab in ("AFC", "NFC") or home_ab in ("AFC", "NFC"):
            return None
        playoff_round = classify_playoff_round(week_num, notes, ev_name)
        if playoff_round is None:
            return None
        notes_blob = " ".join(notes + [ev_name]).upper()
        if "AFC" in notes_blob and "NFC" not in notes_blob:
            playoff_conf = "AFC"
        elif "NFC" in notes_blob and "AFC" not in notes_blob:
            playoff_conf = "NFC"
        elif is_canonical_team(home_ab):
            playoff_conf = TEAM_META[home_ab]["conference"]
        elif is_canonical_team(away_ab):
            playoff_conf = TEAM_META[away_ab]["conference"]
        if playoff_round == "SB":
            playoff_conf = "NFL"

    st_type = (comp.get("status") or {}).get("type") or {}
    completed = bool(st_type.get("completed"))
    state = str(st_type.get("state") or "pre")
    status_name = str(st_type.get("name") or "")
    short_detail = str(st_type.get("shortDetail") or "")
    period = safe_int((comp.get("status") or {}).get("period"), 0)

    away_score = safe_int(away_c.get("score"), 0) if (completed or state == "in") else None
    home_score = safe_int(home_c.get("score"), 0) if (completed or state == "in") else None

    # Linescores
    away_ls = [safe_int(x.get("displayValue", x.get("value")), 0) for x in (away_c.get("linescores") or [])]
    home_ls = [safe_int(x.get("displayValue", x.get("value")), 0) for x in (home_c.get("linescores") or [])]
    overtime = completed and (len(away_ls) > 4 or period > 4 or "OT" in short_detail.upper())

    # Broadcast network
    networks: List[str] = []
    for gb in comp.get("geoBroadcasts") or []:
        sn = (gb.get("media") or {}).get("shortName")
        if sn and sn not in networks:
            networks.append(str(sn))
    if not networks:
        for b in comp.get("broadcasts") or []:
            for nm in b.get("names") or []:
                if nm and nm not in networks:
                    networks.append(str(nm))
    network = "/".join(networks[:2]) if networks else "TBD"

    # Venue
    venue_obj = comp.get("venue") or {}
    v_name = str(venue_obj.get("fullName") or "")
    addr = venue_obj.get("address") or {}
    v_city = str(addr.get("city") or "")
    v_state = str(addr.get("state") or "")
    venue_full = ", ".join(p for p in (v_name, v_city, v_state) if p)

    # Odds
    odds_list = comp.get("odds") or []
    odds_obj = odds_list[0] if odds_list and isinstance(odds_list[0], dict) else {}
    spread_details = odds_obj.get("details")
    over_under = odds_obj.get("overUnder")

    # Canonical gameId
    if season_type == 2:
        game_id = f"wk{week_num}_{away_ab}_{home_ab}"
        label = f"Wk {week_num}: {away_ab} @ {home_ab}"
    else:
        assert playoff_round is not None
        if playoff_round == "SB":
            game_id = "po_sb_LXI"
            label = f"Super Bowl LXI: {away_ab} vs {home_ab}"
        elif playoff_round == "CONF":
            game_id = f"po_conf_{playoff_conf or 'NFL'}"
            label = f"{playoff_conf or ''} Championship: {away_ab} @ {home_ab}".strip()
        else:
            suffix = f"{away_ab}_{home_ab}" if away_ab != "TBD" and home_ab != "TBD" else str(ev.get("id"))
            game_id = f"po_{playoff_round.lower()}_{suffix}"
            label = f"{round_display_name(playoff_round, playoff_conf)}: {away_ab} @ {home_ab}"

    winner = None
    if completed and away_score is not None and home_score is not None:
        if away_score > home_score:
            winner = away_ab
        elif home_score > away_score:
            winner = home_ab
        else:
            winner = "TIE"

    return {
        "espnEventId": str(ev.get("id") or ""),
        "gameId": game_id,
        "seasonType": season_type,
        "week": week_num,
        "playoffRound": playoff_round,
        "playoffConf": playoff_conf,
        "kickoffUtc": str(ev.get("date") or ""),
        "away": away_ab,
        "home": home_ab,
        "awayScore": away_score,
        "homeScore": home_score,
        "awayLinescores": away_ls if away_ls else None,
        "homeLinescores": home_ls if home_ls else None,
        "completed": completed,
        "state": state,
        "statusName": status_name,
        "shortDetail": short_detail,
        "overtime": overtime,
        "winner": winner,
        "network": network,
        "venue": venue_full,
        "spread": spread_details,
        "overUnder": over_under,
        "label": label,
        "notes": notes,
        "neutralSite": bool(comp.get("neutralSite")) or playoff_round == "SB",
    }


def parse_espn_standings(raw_standings: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Parse ESPN conference standings into a 32-team canonical dict sorted by playoffSeed."""
    out: Dict[str, Dict[str, Any]] = {}
    for conf in raw_standings.get("children") or []:
        conf_abbr = str(conf.get("abbreviation") or "").upper()
        entries = (conf.get("standings") or {}).get("entries") or []
        for entry in entries:
            team_obj = entry.get("team") or {}
            ab = norm_abbr(team_obj.get("abbreviation"))
            if ab not in TEAM_META:
                continue
            stats_map = {s.get("name"): s for s in (entry.get("stats") or []) if isinstance(s, dict)}
            w = safe_int(stats_map.get("wins"))
            l = safe_int(stats_map.get("losses"))
            t = safe_int(stats_map.get("ties"))
            pf = safe_int(stats_map.get("pointsFor"))
            pa = safe_int(stats_map.get("pointsAgainst"))
            seed = safe_int(stats_map.get("playoffSeed"), 16)
            clincher = str((stats_map.get("clincher") or {}).get("displayValue") or "").strip().lower()
            streak = str((stats_map.get("streak") or {}).get("displayValue") or "-")
            home_rec = str((stats_map.get("Home") or {}).get("displayValue") or "0-0")
            road_rec = str((stats_map.get("Road") or {}).get("displayValue") or "0-0")
            div_rec_str = str((stats_map.get("vs. Div.") or {}).get("displayValue") or "0-0")
            conf_rec_str = str((stats_map.get("vs. Conf.") or {}).get("displayValue") or "0-0")
            dw, dl, dt_ = parse_wlt(div_rec_str)
            cw, cl, ct = parse_wlt(conf_rec_str)
            clinch_div_date = (stats_map.get("clinchDivisionDate") or {}).get("displayValue")
            clinch_po_date = (stats_map.get("clinchPlayoffDate") or {}).get("displayValue")

            gp = w + l + t
            win_pct = round((w + 0.5 * t) / gp, 4) if gp > 0 else 0.0

            out[ab] = {
                "abbr": ab,
                "name": TEAM_META[ab]["name"],
                "conference": conf_abbr or TEAM_META[ab]["conference"],
                "division": TEAM_META[ab]["division"],
                "espnSeed": seed,
                "wins": w,
                "losses": l,
                "ties": t,
                "gp": gp,
                "record": format_record(w, l, t),
                "winPct": win_pct,
                "pf": pf,
                "pa": pa,
                "pd": pf - pa,
                "homeRecord": home_rec,
                "roadRecord": road_rec,
                "divRecord": format_record(dw, dl, dt_),
                "confRecord": format_record(cw, cl, ct),
                "divW": dw,
                "divL": dl,
                "divT": dt_,
                "confW": cw,
                "confL": cl,
                "confT": ct,
                "streak": streak,
                "clincher": clincher,
                "clinchedBye": clincher == "*",
                "clinchedDiv": clincher in ("*", "z"),
                "clinchedPlayoffs": clincher in ("*", "z", "y", "x"),
                "eliminated": clincher == "e",
                "clinchDivisionDate": clinch_div_date,
                "clinchPlayoffDate": clinch_po_date,
            }
    return out


def parse_bills_game_summary(summary_json: Dict[str, Any], event_game: Dict[str, Any]) -> Dict[str, Any]:
    """Extract linescores, team box score, top performers, recap & win-prob curve for a Bills game."""
    parsed: Dict[str, Any] = {
        "espnEventId": event_game["espnEventId"],
        "quarters": None,
        "boxScore": None,
        "topPerformers": [],
        "headline": None,
        "summary": None,
        "winProbCurve": None,
        "odds": None,
        "predictorBufWinPct": None,
    }

    is_buf_home = event_game["home"] == "BUF"
    opp_ab = event_game["away"] if is_buf_home else event_game["home"]

    # 1. Header linescores
    header_comps = (summary_json.get("header") or {}).get("competitions") or []
    if header_comps:
        hcomp = header_comps[0]
        b_ls: List[int] = []
        o_ls: List[int] = []
        for c in hcomp.get("competitors") or []:
            ab = norm_abbr((c.get("team") or {}).get("abbreviation"))
            vals = [safe_int(x.get("displayValue", x.get("value")), 0) for x in (c.get("linescores") or [])]
            if ab == "BUF":
                b_ls = vals
            else:
                o_ls = vals
        if b_ls and o_ls and len(b_ls) == len(o_ls):
            parsed["quarters"] = {"bills": b_ls, "opp": o_ls, "estimated": False}

    # 2. Team box score
    box_teams = (summary_json.get("boxscore") or {}).get("teams") or []
    team_stats_by_ab: Dict[str, Dict[str, str]] = {}
    for tm in box_teams:
        ab = norm_abbr((tm.get("team") or {}).get("abbreviation"))
        team_stats_by_ab[ab] = {
            str(s.get("name")): str(s.get("displayValue", ""))
            for s in (tm.get("statistics") or [])
            if isinstance(s, dict)
        }
    if "BUF" in team_stats_by_ab and opp_ab in team_stats_by_ab:
        bs = team_stats_by_ab["BUF"]
        os_ = team_stats_by_ab[opp_ab]
        parsed["boxScore"] = {
            "billsTotalYds": safe_int(bs.get("totalYards")),
            "billsPassYds": safe_int(bs.get("netPassingYards")),
            "billsRushYds": safe_int(bs.get("rushingYards")),
            "billsTurnovers": safe_int(bs.get("turnovers")),
            "oppTotalYds": safe_int(os_.get("totalYards")),
            "oppPassYds": safe_int(os_.get("netPassingYards")),
            "oppRushYds": safe_int(os_.get("rushingYards")),
            "oppTurnovers": safe_int(os_.get("turnovers")),
            "billsThirdDown": bs.get("thirdDownEff"),
            "billsRedZone": bs.get("redZoneAttempts"),
            "billsTimeOfPoss": bs.get("possessionTime"),
        }

    # 3. Top performers from leaders & player boxscore
    performers: List[str] = []
    for lteam in summary_json.get("leaders") or []:
        ab = norm_abbr((lteam.get("team") or {}).get("abbreviation"))
        if ab != "BUF":
            continue
        for cat in lteam.get("leaders") or []:
            cat_name = str(cat.get("name") or "")
            if cat_name not in ("passingYards", "rushingYards", "receivingYards", "sacks", "totalTackles"):
                continue
            top_list = cat.get("leaders") or []
            if not top_list:
                continue
            top = top_list[0]
            ath = (top.get("athlete") or {}).get("displayName")
            disp = top.get("displayValue")
            if ath and disp:
                label_suffix = " tackles" if cat_name == "totalTackles" and str(disp).isdigit() else (
                    " sacks" if cat_name == "sacks" and str(disp).replace(".", "", 1).isdigit() else ""
                )
                entry = f"{ath}: {disp}{label_suffix}"
                if entry not in performers:
                    performers.append(entry)
    parsed["topPerformers"] = performers[:6]

    # 4. Article headline & description
    art = summary_json.get("article") or {}
    if isinstance(art, dict):
        if art.get("headline"):
            parsed["headline"] = str(art["headline"]).strip()
        if art.get("description"):
            desc = str(art["description"]).strip()
            desc = re.sub(r"^[A-Z\s,.]+—\s*", "", desc)
            desc = re.sub(r"^—\s*", "", desc)
            parsed["summary"] = desc

    # 5. Downsampled Bills win-probability curve (25 points in [0, 1])
    wp_list = summary_json.get("winprobability") or []
    if isinstance(wp_list, list) and len(wp_list) >= 8:
        n = len(wp_list)
        target_pts = 25
        curve: List[float] = []
        for i in range(target_pts):
            idx = round(i * (n - 1) / (target_pts - 1))
            home_wp = safe_float(wp_list[idx].get("homeWinPercentage"), 0.5)
            buf_wp = home_wp if is_buf_home else (1.0 - home_wp)
            curve.append(round(max(0.0, min(1.0, buf_wp)), 4))
        parsed["winProbCurve"] = curve

    # 6. Pre-game odds & ESPN predictor (for upcoming Bills games)
    pickcenter = summary_json.get("pickcenter") or []
    if pickcenter and isinstance(pickcenter[0], dict):
        pc = pickcenter[0]
        parsed["odds"] = {
            "provider": (pc.get("provider") or {}).get("name"),
            "spread": pc.get("details"),
            "overUnder": pc.get("overUnder"),
        }
    pred = summary_json.get("predictor") or {}
    if isinstance(pred, dict):
        side = pred.get("homeTeam") if is_buf_home else pred.get("awayTeam")
        if isinstance(side, dict) and side.get("gameProjection") is not None:
            parsed["predictorBufWinPct"] = round(safe_float(side.get("gameProjection")), 1)

    return parsed


def fetch_live_espn_bundle(
    existing_data: Optional[Dict[str, Any]] = None,
    save_snapshot_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Fetch complete 2026 NFL regular + postseason schedule, standings, and Bills details."""
    t0 = time.perf_counter()

    def _fetch_reg_week(wk: int) -> Tuple[int, Dict[str, Any]]:
        url = f"{ESPN_BASE}/site/v2/sports/football/nfl/scoreboard?dates={SEASON_YEAR}&seasontype=2&week={wk}"
        return (wk, http_get_json(url))

    def _fetch_post_week(wk: int) -> Tuple[int, Dict[str, Any]]:
        url = f"{ESPN_BASE}/site/v2/sports/football/nfl/scoreboard?dates={SEASON_YEAR}&seasontype=3&week={wk}"
        return (wk, http_get_json(url))

    with ThreadPoolExecutor(max_workers=6) as pool:
        reg_futs = [pool.submit(_fetch_reg_week, w) for w in range(1, 19)]
        post_futs = [pool.submit(_fetch_post_week, w) for w in range(1, 6)]
        standings_fut = pool.submit(
            http_get_json, f"{ESPN_BASE}/v2/sports/football/nfl/standings?season={SEASON_YEAR}"
        )
        team_stats_fut = pool.submit(
            http_get_json, f"{ESPN_BASE}/site/v2/sports/football/nfl/teams/buf/statistics?season={SEASON_YEAR}"
        )

        reg_weeks_raw = {w: raw for w, raw in (f.result() for f in reg_futs)}
        post_weeks_raw = {w: raw for w, raw in (f.result() for f in post_futs)}
        standings_raw = standings_fut.result()
        try:
            buf_team_stats_raw = team_stats_fut.result()
        except UpdaterError:
            buf_team_stats_raw = None

    reg_games: List[Dict[str, Any]] = []
    for wk in range(1, 19):
        for ev in reg_weeks_raw[wk].get("events") or []:
            parsed = parse_scoreboard_event(ev, season_type=2, week_num=wk)
            if parsed:
                reg_games.append(parsed)

    post_games: List[Dict[str, Any]] = []
    for wk in range(1, 6):
        for ev in post_weeks_raw[wk].get("events") or []:
            parsed = parse_scoreboard_event(ev, season_type=3, week_num=wk)
            if parsed:
                post_games.append(parsed)

    standings_map = parse_espn_standings(standings_raw)

    # Identify Bills games needing summary enrichment:
    # - Any completed Bills game (latest 2 reg-season + any missing quarters/boxScore/winProbCurve + all completed playoff Bills games)
    # - Plus next upcoming Bills game (for live spread/O/U & ESPN predictor)
    existing_sched_by_wk: Dict[Tuple[int, int], Dict[str, Any]] = {}
    if existing_data and isinstance(existing_data.get("schedule"), list):
        for g in existing_data["schedule"]:
            st = 3 if g.get("isPlayoff") else 2
            existing_sched_by_wk[(st, safe_int(g.get("week")))] = g

    bills_all = [g for g in reg_games + post_games if g["away"] == "BUF" or g["home"] == "BUF"]
    bills_completed = [g for g in bills_all if g["completed"]]
    bills_upcoming = [g for g in bills_all if not g["completed"]]

    summary_targets: Dict[str, Dict[str, Any]] = {}
    for g in bills_completed:
        ex = existing_sched_by_wk.get((g["seasonType"], g["week"]))
        needs = (
            ex is None
            or ex.get("status") != "final"
            or ex.get("quarters") is None
            or ex.get("boxScore") is None
            or ex.get("winProbCurve") is None
            or g == bills_completed[-1]
            or g["seasonType"] == 3
        )
        if needs and g["espnEventId"]:
            summary_targets[g["espnEventId"]] = g
    if bills_upcoming and bills_upcoming[0]["espnEventId"]:
        summary_targets[bills_upcoming[0]["espnEventId"]] = bills_upcoming[0]

    # Fetch Bills summaries & athlete stats concurrently
    def _fetch_summary(ev_id: str) -> Tuple[str, Optional[Dict[str, Any]]]:
        try:
            raw = http_get_json(f"{ESPN_BASE}/site/v2/sports/football/nfl/summary?event={ev_id}", retries=2, timeout=12.0)
            return (ev_id, raw)
        except UpdaterError:
            return (ev_id, None)

    unique_athlete_ids = sorted(set(BILLS_ATHLETE_ESPN_IDS.values()))

    def _fetch_athlete(aid: str) -> Tuple[str, Optional[Dict[str, Any]]]:
        url = f"{ESPN_CORE_BASE}/seasons/{SEASON_YEAR}/types/2/athletes/{aid}/statistics/0"
        try:
            raw = http_get_json(url, retries=2, timeout=10.0)
            return (aid, raw)
        except UpdaterError:
            return (aid, None)

    def _fetch_rushing_leaders() -> Optional[List[Dict[str, Any]]]:
        try:
            ldr_url = f"{ESPN_CORE_BASE}/seasons/{SEASON_YEAR}/types/2/leaders?limit=5"
            ldr_raw = http_get_json(ldr_url, retries=2, timeout=10.0)
            rush_cat = None
            for cat in (ldr_raw.get("categories") or []):
                if cat.get("name") == "rushingYards":
                    rush_cat = cat
                    break
            if not rush_cat:
                return None
            out_rows: List[Dict[str, Any]] = []
            for rank_i, item in enumerate((rush_cat.get("leaders") or [])[:4], start=1):
                ath_ref = (item.get("athlete") or {}).get("$ref")
                tm_ref = (item.get("team") or {}).get("$ref")
                st_ref = (item.get("statistics") or {}).get("$ref")
                if not ath_ref or not tm_ref:
                    continue
                ath_d = http_get_json(ath_ref, retries=1, timeout=8.0)
                tm_d = http_get_json(tm_ref, retries=1, timeout=8.0)
                abbr = norm_abbr(tm_d.get("abbreviation"))
                yds = int(round(safe_float(item.get("value"))))
                att = 0
                tds = 0
                avg = 0.0
                gp_p = 0
                if st_ref:
                    try:
                        st_d = http_get_json(st_ref, retries=1, timeout=8.0)
                        for sc in ((st_d.get("splits") or {}).get("categories") or []):
                            cname = sc.get("name")
                            smap = {s.get("name"): safe_float(s.get("value")) for s in (sc.get("stats") or [])}
                            if cname == "general" and smap.get("gamesPlayed", 0) > 0:
                                gp_p = int(round(smap["gamesPlayed"]))
                            elif cname == "rushing":
                                att = int(round(smap.get("rushingAttempts", 0)))
                                tds = int(round(smap.get("rushingTouchdowns", 0)))
                                avg = round(smap.get("yardsPerRushAttempt", 0.0), 1)
                                if smap.get("rushingYards", 0) > 0:
                                    yds = int(round(smap["rushingYards"]))
                    except UpdaterError:
                        pass
                out_rows.append({
                    "rank": rank_i,
                    "name": str(ath_d.get("displayName") or ""),
                    "abbr": abbr,
                    "yards": yds,
                    "att": att,
                    "avg": avg if avg > 0 else (round(yds / att, 1) if att > 0 else 0.0),
                    "tds": tds,
                    "gamesPlayed": gp_p,
                })
            return out_rows if len(out_rows) >= 2 else None
        except UpdaterError:
            return None

    bills_summaries_raw: Dict[str, Dict[str, Any]] = {}
    bills_summaries_parsed: Dict[str, Dict[str, Any]] = {}
    athlete_stats_raw: Dict[str, Dict[str, Any]] = {}
    rushing_leaders_raw: Optional[List[Dict[str, Any]]] = None

    with ThreadPoolExecutor(max_workers=6) as pool:
        sum_futs = [pool.submit(_fetch_summary, eid) for eid in summary_targets]
        ath_futs = [pool.submit(_fetch_athlete, aid) for aid in unique_athlete_ids]
        rush_fut = pool.submit(_fetch_rushing_leaders)

        for eid, raw in (f.result() for f in sum_futs):
            if raw is not None:
                bills_summaries_raw[eid] = raw
                bills_summaries_parsed[eid] = parse_bills_game_summary(raw, summary_targets[eid])
        for aid, raw in (f.result() for f in ath_futs):
            if raw is not None:
                athlete_stats_raw[aid] = raw
        rushing_leaders_raw = rush_fut.result()

    bundle = {
        "sourceType": "espn_live",
        "fetchedAtUtc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "fetchSeconds": round(time.perf_counter() - t0, 2),
        "regGames": reg_games,
        "postGames": post_games,
        "standings": standings_map,
        "billsSummaries": bills_summaries_parsed,
        "bufTeamStats": buf_team_stats_raw,
        "athleteStats": athlete_stats_raw,
        "rushingLeaders": rushing_leaders_raw,
        "snapshotExtras": None,
    }

    if save_snapshot_path is not None:
        save_obj = copy.deepcopy(bundle)
        save_obj["sourceType"] = "espn_raw_snapshot"
        save_snapshot_path.parent.mkdir(parents=True, exist_ok=True)
        save_snapshot_path.write_text(json.dumps(save_obj, indent=2), encoding="utf-8")

    return bundle


def load_snapshot_bundle(
    snapshot_path: Path,
    existing_data: Optional[Dict[str, Any]] = None,
    existing_sim: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Load either:
      (a) a full ESPN raw snapshot saved with `--save-snapshot`, OR
      (b) a curated post-game intel snapshot (e.g. `snapshots/post-game-intel.json`).
    """
    raw = json.loads(snapshot_path.read_text(encoding="utf-8"))

    # Case (a): Full ESPN snapshot
    if raw.get("sourceType") in ("espn_raw_snapshot", "espn_live") and "regGames" in raw and "standings" in raw:
        raw["sourceType"] = "snapshot_espn"
        return raw

    # Case (b): Curated post-xmas-wk16-intel.json format
    if "standings" not in raw or "afc" not in raw["standings"] or "nfc" not in raw["standings"]:
        raise UpdaterError(f"Unrecognized snapshot schema in {snapshot_path}")

    standings_map: Dict[str, Dict[str, Any]] = {}
    for conf_key, conf_name in (("afc", "AFC"), ("nfc", "NFC")):
        for row in raw["standings"][conf_key]:
            ab = norm_abbr(row.get("team") or row.get("espnAbbrev"))
            if ab not in TEAM_META:
                continue
            w = safe_int(row.get("wins"))
            l = safe_int(row.get("losses"))
            t = safe_int(row.get("ties"))
            pf = safe_int(row.get("pointsFor"))
            pa = safe_int(row.get("pointsAgainst"))
            dw, dl, dt_ = parse_wlt(str(row.get("divRecord") or "0-0"))
            cw, cl, ct = parse_wlt(str(row.get("confRecord") or "0-0"))
            clincher = str(row.get("clincher") or "").strip().lower()
            gp = w + l + t
            standings_map[ab] = {
                "abbr": ab,
                "name": TEAM_META[ab]["name"],
                "conference": conf_name,
                "division": TEAM_META[ab]["division"],
                "espnSeed": safe_int(row.get("seed"), 16),
                "wins": w,
                "losses": l,
                "ties": t,
                "gp": gp,
                "record": format_record(w, l, t),
                "winPct": round((w + 0.5 * t) / gp, 4) if gp > 0 else 0.0,
                "pf": pf,
                "pa": pa,
                "pd": pf - pa,
                "homeRecord": str(row.get("homeRecord") or "0-0"),
                "roadRecord": str(row.get("roadRecord") or "0-0"),
                "divRecord": format_record(dw, dl, dt_),
                "confRecord": format_record(cw, cl, ct),
                "divW": dw,
                "divL": dl,
                "divT": dt_,
                "confW": cw,
                "confL": cl,
                "confT": ct,
                "streak": str(row.get("streak") or "-"),
                "clincher": clincher,
                "clinchedBye": clincher == "*",
                "clinchedDiv": clincher in ("*", "z"),
                "clinchedPlayoffs": clincher in ("*", "z", "y", "x"),
                "eliminated": clincher == "e",
                "clinchDivisionDate": None,
                "clinchPlayoffDate": None,
            }

    # Reconstruct completed & remaining Weeks 16-18 games from snapshot
    completed_wk16_by_pair: Dict[Tuple[str, str], Dict[str, Any]] = {}
    wk16_buf = raw.get("wk16BillsGame") or {}
    if wk16_buf.get("status") == "FINAL":
        a = norm_abbr((wk16_buf.get("away") or {}).get("team", "BUF"))
        h = norm_abbr((wk16_buf.get("home") or {}).get("team", "DEN"))
        sa = safe_int((wk16_buf.get("away") or {}).get("score"))
        sh = safe_int((wk16_buf.get("home") or {}).get("score"))
        a_ls_d = (wk16_buf.get("away") or {}).get("linescores") or {}
        h_ls_d = (wk16_buf.get("home") or {}).get("linescores") or {}
        a_ls = [safe_int(a_ls_d.get(q)) for q in ("Q1", "Q2", "Q3", "Q4")]
        h_ls = [safe_int(h_ls_d.get(q)) for q in ("Q1", "Q2", "Q3", "Q4")]
        if a_ls_d.get("OT") is not None:
            a_ls.append(safe_int(a_ls_d.get("OT")))
            h_ls.append(safe_int(h_ls_d.get("OT")))
        completed_wk16_by_pair[(a, h)] = {
            "espnEventId": str(wk16_buf.get("espnEventId") or "401873142"),
            "awayScore": sa,
            "homeScore": sh,
            "awayLinescores": a_ls,
            "homeLinescores": h_ls,
            "kickoffUtc": str(wk16_buf.get("kickoffUtc") or "2026-12-25T21:30Z"),
            "network": str(wk16_buf.get("network") or "Netflix"),
            "venue": f"{wk16_buf.get('venue', '')}, {wk16_buf.get('city', '')}".strip(", "),
        }
    for og in raw.get("otherCompletedWk16Games") or []:
        a = norm_abbr((og.get("away") or {}).get("team"))
        h = norm_abbr((og.get("home") or {}).get("team"))
        completed_wk16_by_pair[(a, h)] = {
            "espnEventId": str(og.get("espnEventId") or ""),
            "awayScore": safe_int((og.get("away") or {}).get("score")),
            "homeScore": safe_int((og.get("home") or {}).get("score")),
            "awayLinescores": (og.get("away") or {}).get("linescores"),
            "homeLinescores": (og.get("home") or {}).get("linescores"),
            "kickoffUtc": str(og.get("kickoffUtc") or ""),
            "network": str(og.get("network") or "TBD"),
            "venue": str(og.get("venue") or ""),
        }

    rem_wk16_by_pair: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for rg in raw.get("remainingWk16Games") or []:
        a = norm_abbr(rg.get("away"))
        h = norm_abbr(rg.get("home"))
        rem_wk16_by_pair[(a, h)] = rg

    next_buf = raw.get("nextBillsGame") or {}

    reg_games: List[Dict[str, Any]] = []
    # Include completed Bills games Wk 1..15 from existing_data so calibration has full history
    if existing_data and isinstance(existing_data.get("schedule"), list):
        for g in existing_data["schedule"]:
            wk = safe_int(g.get("week"))
            if g.get("isPlayoff") or wk >= 16 or g.get("status") != "final":
                continue
            opp = norm_abbr(g.get("opponentAbbr"))
            if opp not in TEAM_META:
                continue
            is_home = g.get("location") == "home"
            a, h = (opp, "BUF") if is_home else ("BUF", opp)
            bs, os_ = safe_int(g.get("billsScore")), safe_int(g.get("oppScore"))
            sa, sh = (os_, bs) if is_home else (bs, os_)
            reg_games.append({
                "espnEventId": str(g.get("espnEventId") or ""),
                "gameId": f"wk{wk}_{a}_{h}",
                "seasonType": 2,
                "week": wk,
                "playoffRound": None,
                "playoffConf": None,
                "kickoffUtc": str(g.get("kickoffUtc") or ""),
                "away": a,
                "home": h,
                "awayScore": sa,
                "homeScore": sh,
                "awayLinescores": None,
                "homeLinescores": None,
                "completed": True,
                "state": "post",
                "statusName": "STATUS_FINAL",
                "shortDetail": "Final",
                "overtime": bool(g.get("overtime")),
                "winner": a if sa > sh else (h if sh > sa else "TIE"),
                "network": str(g.get("network") or "TBD"),
                "venue": str(g.get("venue") or ""),
                "spread": None,
                "overUnder": None,
                "label": f"Wk {wk}: {a} @ {h}",
                "notes": [],
                "neutralSite": False,
            })

    # Add Weeks 16..18 canonical slate
    for wk, a, h, default_utc, default_net in WEEKS_16_18_SCHEDULE_FALLBACK:
        gid = f"wk{wk}_{a}_{h}"
        if wk == 16 and (a, h) in completed_wk16_by_pair:
            cinfo = completed_wk16_by_pair[(a, h)]
            sa, sh = cinfo["awayScore"], cinfo["homeScore"]
            reg_games.append({
                "espnEventId": cinfo["espnEventId"],
                "gameId": gid,
                "seasonType": 2,
                "week": wk,
                "playoffRound": None,
                "playoffConf": None,
                "kickoffUtc": cinfo["kickoffUtc"] or default_utc,
                "away": a,
                "home": h,
                "awayScore": sa,
                "homeScore": sh,
                "awayLinescores": cinfo["awayLinescores"],
                "homeLinescores": cinfo["homeLinescores"],
                "completed": True,
                "state": "post",
                "statusName": "STATUS_FINAL",
                "shortDetail": "Final",
                "overtime": bool(cinfo["awayLinescores"] and len(cinfo["awayLinescores"]) > 4),
                "winner": a if sa > sh else (h if sh > sa else "TIE"),
                "network": cinfo["network"] or default_net,
                "venue": cinfo["venue"],
                "spread": None,
                "overUnder": None,
                "label": f"Wk {wk}: {a} @ {h}",
                "notes": [],
                "neutralSite": False,
            })
        else:
            rinfo = rem_wk16_by_pair.get((a, h), {}) if wk == 16 else {}
            is_next_buf = (
                wk == safe_int(next_buf.get("week"))
                and ("BUF" in (a, h))
                and norm_abbr(next_buf.get("opponent")) in (a, h)
            )
            spread = rinfo.get("spread")
            ou = rinfo.get("overUnder")
            kickoff = rinfo.get("kickoffUtc") or default_utc
            net = rinfo.get("network") or default_net
            venue = rinfo.get("venue") or ""
            eid = str(rinfo.get("espnEventId") or "")
            if is_next_buf:
                eid = str(next_buf.get("espnEventId") or eid)
                kickoff = str(next_buf.get("kickoffUtc") or kickoff)
                net = str(next_buf.get("network") or net)
                venue = f"{next_buf.get('venue', '')}, {next_buf.get('city', '')}".strip(", ")
                eo = next_buf.get("earlyOdds") or {}
                spread = eo.get("spread") or spread
                ou = eo.get("overUnder") or ou
            reg_games.append({
                "espnEventId": eid,
                "gameId": gid,
                "seasonType": 2,
                "week": wk,
                "playoffRound": None,
                "playoffConf": None,
                "kickoffUtc": kickoff,
                "away": a,
                "home": h,
                "awayScore": None,
                "homeScore": None,
                "awayLinescores": None,
                "homeLinescores": None,
                "completed": False,
                "state": "pre",
                "statusName": "STATUS_SCHEDULED",
                "shortDetail": "Scheduled",
                "overtime": False,
                "winner": None,
                "network": net,
                "venue": venue,
                "spread": spread,
                "overUnder": ou,
                "label": f"Wk {wk}: {a} @ {h}",
                "notes": [],
                "neutralSite": False,
            })

    # Build parsed summary for wk16BillsGame from snapshot
    bills_summaries: Dict[str, Dict[str, Any]] = {}
    if wk16_buf.get("status") == "FINAL":
        eid = str(wk16_buf.get("espnEventId") or "401873142")
        tb_buf = (wk16_buf.get("teamBoxScore") or {}).get("BUF") or {}
        tb_den = (wk16_buf.get("teamBoxScore") or {}).get("DEN") or {}
        a_ls_d = (wk16_buf.get("away") or {}).get("linescores") or {}
        h_ls_d = (wk16_buf.get("home") or {}).get("linescores") or {}
        b_ls = [safe_int(a_ls_d.get(q)) for q in ("Q1", "Q2", "Q3", "Q4")]
        o_ls = [safe_int(h_ls_d.get(q)) for q in ("Q1", "Q2", "Q3", "Q4")]
        ps_buf = (wk16_buf.get("playerStats") or {}).get("BUF") or {}
        top_p: List[str] = []
        if "Josh Allen" in ps_buf:
            top_p.append(f"Josh Allen: {ps_buf['Josh Allen'].get('passing', '')}")
        if "DJ Moore" in ps_buf:
            top_p.append(f"D.J. Moore: {ps_buf['DJ Moore'].get('receiving', '')}")
        if "Khalil Shakir" in ps_buf:
            top_p.append(f"Khalil Shakir: {ps_buf['Khalil Shakir'].get('receiving', '')}")
        if "Dalton Kincaid" in ps_buf:
            top_p.append(f"Dalton Kincaid: {ps_buf['Dalton Kincaid'].get('receiving', '')}")
        if "James Cook III" in ps_buf:
            top_p.append(f"James Cook: {ps_buf['James Cook III'].get('rushing', '')}; {ps_buf['James Cook III'].get('receiving', '')}")
        def_buf = ps_buf.get("defense") or {}
        if "Terrel Bernard" in def_buf:
            top_p.append(f"Terrel Bernard: {def_buf['Terrel Bernard']}")
        bills_summaries[eid] = {
            "espnEventId": eid,
            "quarters": {"bills": b_ls, "opp": o_ls, "estimated": False},
            "boxScore": {
                "billsTotalYds": safe_int(tb_buf.get("totalYards")),
                "billsPassYds": safe_int(tb_buf.get("netPassingYards")),
                "billsRushYds": safe_int(tb_buf.get("rushingYards")),
                "billsTurnovers": safe_int(tb_buf.get("turnovers")),
                "oppTotalYds": safe_int(tb_den.get("totalYards")),
                "oppPassYds": safe_int(tb_den.get("netPassingYards")),
                "oppRushYds": safe_int(tb_den.get("rushingYards")),
                "oppTurnovers": safe_int(tb_den.get("turnovers")),
                "billsThirdDown": tb_buf.get("thirdDownEff"),
                "billsRedZone": tb_buf.get("redZoneEff"),
                "billsTimeOfPoss": tb_buf.get("timeOfPossession"),
            },
            "topPerformers": top_p,
            "headline": wk16_buf.get("recapHeadline"),
            "summary": wk16_buf.get("historicStreakSnapped"),
            "winProbCurve": None,
            "odds": None,
            "predictorBufWinPct": None,
        }

    # Inherit baseline SoS from existing_sim when full 272-game opponent history isn't in curated snapshot
    prior_sos: Dict[str, float] = {}
    if existing_sim and isinstance(existing_sim.get("allTeams"), dict):
        for ab, t in existing_sim["allTeams"].items():
            if ab in TEAM_META:
                # srs = mov + sos -> sos = srs - (pf-pa)/gp
                gp = max(1, safe_int(t.get("pf")) and len(str(t.get("currentRecord", ""))) and sum(parse_wlt(t.get("currentRecord", ""))))
                mov_old = (safe_float(t.get("pf")) - safe_float(t.get("pa"))) / gp
                prior_sos[ab] = round(safe_float(t.get("srs")) - mov_old, 2)

    return {
        "sourceType": "snapshot_curated",
        "fetchedAtUtc": str(raw.get("asOfUtc") or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")),
        "fetchSeconds": 0.0,
        "regGames": reg_games,
        "postGames": [],
        "standings": standings_map,
        "billsSummaries": bills_summaries,
        "bufTeamStats": None,
        "athleteStats": {},
        "priorSos": prior_sos,
        "snapshotExtras": raw,
    }


def validate_ingested_bundle(bundle: Dict[str, Any]) -> None:
    """Strict pre-computation schema validation so an API outage never corrupts index.html."""
    standings = bundle.get("standings") or {}
    if len(standings) != 32:
        raise UpdaterError(f"Expected 32 NFL teams in standings, got {len(standings)}")
    missing = [ab for ab in TEAM_META if ab not in standings]
    if missing:
        raise UpdaterError(f"Missing canonical teams in standings: {missing}")

    reg_games = bundle.get("regGames") or []
    if bundle.get("sourceType") in ("espn_live", "snapshot_espn"):
        if len(reg_games) != 272:
            raise UpdaterError(f"Expected 272 regular-season games from ESPN, got {len(reg_games)}")
    else:
        if len(reg_games) < 44:
            raise UpdaterError(f"Too few regular-season games in snapshot: {len(reg_games)}")

    # Verify every team has 17 total regular-season games when full schedule is present
    rem_by_team: Dict[str, int] = defaultdict(int)
    for g in reg_games:
        if g["away"] not in TEAM_META or g["home"] not in TEAM_META:
            raise UpdaterError(f"Invalid team abbreviation in regular-season game: {g['away']} @ {g['home']}")
        if g["completed"]:
            if g["awayScore"] is None or g["homeScore"] is None or g["awayScore"] < 0 or g["homeScore"] < 0:
                raise UpdaterError(f"Corrupt score on completed game {g['gameId']}: {g['awayScore']}-{g['homeScore']}")
        else:
            rem_by_team[g["away"]] += 1
            rem_by_team[g["home"]] += 1

    for ab, st in standings.items():
        tot = st["gp"] + rem_by_team[ab]
        if tot != 17:
            raise UpdaterError(
                f"17-game invariant failed for {ab}: gp={st['gp']} + remaining={rem_by_team[ab]} = {tot}"
            )


# ---------------------------------------------------------------------------
# 2. Power Ratings (Iterative SRS + Pythagorean + Smoothed Record)
# ---------------------------------------------------------------------------
def logistic_win_prob(rating_a: float, rating_b: float, hfa_a: float = 0.0) -> float:
    diff = (rating_a - rating_b) + hfa_a
    # Clamp exponent to avoid overflow on extreme hypothetical deltas
    x = max(-40.0, min(40.0, -diff / LOGISTIC_SCALE_PTS))
    return 1.0 / (1.0 + math.exp(x))


def logit_to_spread(prob: float) -> float:
    p = max(0.01, min(0.99, prob))
    return LOGISTIC_SCALE_PTS * math.log(p / (1.0 - p))


def compute_power_ratings(bundle: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """
    Compute zero-centered neutral-field spread ratings for all 32 teams:
      R_i = zero_center(0.45*(0.90*SRS_i) + 0.30*(PythSpread_i + 0.5*SoS_i) + 0.25*(RecSpread_i + 0.5*SoS_i))
    Uses exact iterative SRS across all completed 2026 regular-season (+ completed playoff) games
    when full game history is available; falls back to standings MoV + prior SoS for curated snapshots.
    """
    standings = bundle["standings"]
    reg_games = bundle["regGames"]
    post_games = bundle.get("postGames") or []

    # Check if we have full game-by-game history (full ESPN fetch or full snapshot)
    completed_all = [
        g for g in (reg_games + post_games)
        if g["completed"] and is_canonical_team(g["away"]) and is_canonical_team(g["home"])
    ]
    full_history = bundle.get("sourceType") in ("espn_live", "snapshot_espn") and len(completed_all) >= 200

    sos_map: Dict[str, float] = {}
    mov_map: Dict[str, float] = {}
    srs_map: Dict[str, float] = {}

    if full_history:
        opps: Dict[str, List[str]] = defaultdict(list)
        margins: Dict[str, List[float]] = defaultdict(list)
        for g in completed_all:
            a, h = g["away"], g["home"]
            sa, sh = float(g["awayScore"]), float(g["homeScore"])
            opps[a].append(h)
            margins[a].append(sa - sh)
            opps[h].append(a)
            margins[h].append(sh - sa)

        for ab in TEAM_META:
            mov_map[ab] = (sum(margins[ab]) / len(margins[ab])) if margins[ab] else 0.0
        srs = dict(mov_map)
        for _ in range(120):
            nxt: Dict[str, float] = {}
            for ab in TEAM_META:
                opp_avg = (sum(srs[o] for o in opps[ab]) / len(opps[ab])) if opps[ab] else 0.0
                nxt[ab] = mov_map[ab] + opp_avg
            mean_s = sum(nxt.values()) / len(nxt)
            max_diff = 0.0
            for ab in TEAM_META:
                val = nxt[ab] - mean_s
                diff = abs(val - srs[ab])
                if diff > max_diff:
                    max_diff = diff
                srs[ab] = val
            if max_diff < 1e-9:
                break
        for ab in TEAM_META:
            srs_map[ab] = srs[ab]
            sos_map[ab] = srs[ab] - mov_map[ab]
    else:
        prior_sos = bundle.get("priorSos") or {}
        for ab, st in standings.items():
            gp = max(1, st["gp"])
            mov_map[ab] = (st["pf"] - st["pa"]) / gp
            sos_map[ab] = float(prior_sos.get(ab, 0.0))
            srs_map[ab] = mov_map[ab] + sos_map[ab]

    # Blend rating components (include completed playoff PF/PA/W/L in power rating if any)
    po_extra: Dict[str, List[int]] = {ab: [0, 0, 0, 0, 0] for ab in TEAM_META}  # w, l, t, pf, pa
    for g in post_games:
        if g["completed"] and is_canonical_team(g["away"]) and is_canonical_team(g["home"]):
            a, h = g["away"], g["home"]
            sa, sh = int(g["awayScore"]), int(g["homeScore"])
            po_extra[a][3] += sa
            po_extra[a][4] += sh
            po_extra[h][3] += sh
            po_extra[h][4] += sa
            if sa > sh:
                po_extra[a][0] += 1
                po_extra[h][1] += 1
            elif sh > sa:
                po_extra[h][0] += 1
                po_extra[a][1] += 1
            else:
                po_extra[a][2] += 1
                po_extra[h][2] += 1

    teams: Dict[str, Dict[str, Any]] = {}
    for ab in ID_TO_ABBR:
        st = standings[ab]
        pw, pl, pt, ppf, ppa = po_extra[ab]
        tot_w = st["wins"] + pw
        tot_l = st["losses"] + pl
        tot_t = st["ties"] + pt
        tot_gp = max(1, tot_w + tot_l + tot_t)
        tot_pf = max(1, st["pf"] + ppf)
        tot_pa = max(1, st["pa"] + ppa)

        mov = mov_map[ab]
        sos = sos_map[ab]
        srs = srs_map[ab]
        srs_adj = SRS_SHRINKAGE * srs

        pyth_pct = (tot_pf ** PYTH_EXP) / ((tot_pf ** PYTH_EXP) + (tot_pa ** PYTH_EXP))
        pyth_spread = logit_to_spread(pyth_pct) + 0.5 * sos

        sm_w = (tot_w + 0.5 * tot_t + 0.5 * RECORD_PRIOR_GAMES) / (tot_gp + RECORD_PRIOR_GAMES)
        rec_spread = logit_to_spread(sm_w) + 0.5 * sos

        raw_rating = W_SRS * srs_adj + W_PYTH * pyth_spread + W_REC * rec_spread

        teams[ab] = {
            **st,
            "id": ABBR_TO_ID[ab],
            "confIdx": TEAM_META[ab]["confIdx"],
            "divIdx": TEAM_META[ab]["divIdx"],
            "mov": round(mov, 2),
            "sos": round(sos, 2),
            "srs": round(srs, 2),
            "pythWinPct": round(pyth_pct, 4),
            "pythSpread": round(pyth_spread, 2),
            "recSpread": round(rec_spread, 2),
            "rawRating": raw_rating,
            "postseasonWins": pw,
            "postseasonLosses": pl,
        }

    mean_r = sum(t["rawRating"] for t in teams.values()) / N_TEAMS
    for t in teams.values():
        r = t["rawRating"] - mean_r
        t["rating"] = round(r, 3)
        t["elo"] = round(1500.0 + ELO_PER_PT * r, 1)
        del t["rawRating"]

    return teams


# ---------------------------------------------------------------------------
# 3. Head-to-Head Matrix & Playoff State Extraction
# ---------------------------------------------------------------------------
# Pre-Week-16 verified H2H fallback used ONLY when loading a curated snapshot
# without full Weeks 1-15 game-by-game ESPN data.
FALLBACK_PRE_WK16_H2H: List[Tuple[str, str]] = [
    ("BUF", "KC"), ("NE", "BUF"), ("NE", "BUF"), ("NE", "KC"),
    ("DEN", "JAX"), ("JAX", "CIN"), ("JAX", "PIT"), ("JAX", "CLE"), ("JAX", "NE"),
    ("KC", "DEN"), ("DEN", "KC"), ("LV", "NYJ"),
    ("BUF", "CHI"), ("BUF", "DET"), ("BUF", "MIN"), ("BUF", "LAR"), ("BUF", "GB"),
    ("SF", "LAR"), ("CHI", "JAX"), ("CHI", "DET"),
    ("DET", "MIN"), ("DET", "MIN"), ("WAS", "NYG"), ("HOU", "PHI"),
]


def build_h2h_pairs(bundle: Dict[str, Any]) -> List[Tuple[str, str]]:
    """Build list of (winner, loser) from all completed 2026 regular-season games."""
    pairs: List[Tuple[str, str]] = []
    if bundle.get("sourceType") in ("espn_live", "snapshot_espn"):
        for g in bundle["regGames"]:
            if g["completed"] and g["winner"] in (g["away"], g["home"]):
                w = g["winner"]
                l = g["home"] if w == g["away"] else g["away"]
                pairs.append((w, l))
    else:
        pairs.extend(FALLBACK_PRE_WK16_H2H)
        for g in bundle["regGames"]:
            if g["week"] >= 16 and g["completed"] and g["winner"] in (g["away"], g["home"]):
                w = g["winner"]
                l = g["home"] if w == g["away"] else g["away"]
                if (w, l) != ("HOU", "PHI"):  # already in fallback
                    pairs.append((w, l))
    return pairs


def extract_playoff_state(
    bundle: Dict[str, Any],
    teams: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Build structured playoff state handling pre-playoffs, live Wild Card / Divisional /
    Conf Championships / Super Bowl LXI, and completed postseason.
    """
    rem_reg = [g for g in bundle["regGames"] if not g["completed"]]
    reg_complete = len(rem_reg) == 0

    locked_seeds: Dict[str, List[str]] = {"AFC": [], "NFC": []}
    if reg_complete:
        for conf in ("AFC", "NFC"):
            c_teams = [t for t in teams.values() if t["conference"] == conf]
            c_teams.sort(key=lambda x: x["espnSeed"])
            locked_seeds[conf] = [t["abbr"] for t in c_teams[:7]]

    completed_po: List[Dict[str, Any]] = []
    scheduled_po: List[Dict[str, Any]] = []
    sb_completed_winner: Optional[str] = None

    for g in bundle.get("postGames") or []:
        r = g.get("playoffRound")
        if r not in ("WC", "DIV", "CONF", "SB"):
            continue
        if g["completed"] and is_canonical_team(g["away"]) and is_canonical_team(g["home"]):
            entry = {
                "gameId": g["gameId"],
                "espnEventId": g["espnEventId"],
                "round": r,
                "conference": g["playoffConf"],
                "away": g["away"],
                "home": g["home"],
                "awayScore": g["awayScore"],
                "homeScore": g["homeScore"],
                "winner": g["winner"],
                "overtime": g["overtime"],
                "kickoffUtc": g["kickoffUtc"],
                "network": g["network"],
                "venue": g["venue"],
            }
            completed_po.append(entry)
            if r == "SB" and g["winner"] in (g["away"], g["home"]):
                sb_completed_winner = g["winner"]
        elif is_canonical_team(g["away"]) and is_canonical_team(g["home"]):
            scheduled_po.append({
                "gameId": g["gameId"],
                "espnEventId": g["espnEventId"],
                "round": r,
                "conference": g["playoffConf"],
                "away": g["away"],
                "home": g["home"],
                "kickoffUtc": g["kickoffUtc"],
                "network": g["network"],
                "venue": g["venue"],
                "label": g["label"],
                "spread": g["spread"],
                "overUnder": g["overUnder"],
                "neutralSite": g["neutralSite"],
            })

    if sb_completed_winner:
        season_phase = "complete"
    elif reg_complete:
        season_phase = "playoffs"
    else:
        season_phase = "regular"

    return {
        "seasonPhase": season_phase,
        "regularSeasonComplete": reg_complete,
        "lockedSeeds": locked_seeds,
        "completedPlayoffGames": completed_po,
        "scheduledPlayoffGames": scheduled_po,
        "superBowlWinner": sb_completed_winner,
    }


# ---------------------------------------------------------------------------
# 4. Ultra-Fast Pure-Python 20,000-Trial Monte Carlo Engine
# ---------------------------------------------------------------------------
def _sort_group_fast(
    ids: List[int],
    is_division: bool,
    wins: List[float],
    div_wins: List[float],
    conf_wins: List[float],
    h2h: List[int],
    ratings: List[float],
) -> List[int]:
    """Authentic NFL tiebreaker sorting on integer team IDs (0..31)."""
    # Sort descending by wins first
    ids.sort(key=lambda x: wins[x], reverse=True)
    n = len(ids)
    i = 0
    while i < n:
        w_val = wins[ids[i]]
        j = i + 1
        while j < n and wins[ids[j]] == w_val:
            j += 1
        tie_len = j - i
        if tie_len == 2:
            a, b = ids[i], ids[i + 1]
            head = h2h[a * 32 + b]
            swap = False
            if head != 0:
                swap = head < 0
            elif is_division and div_wins[a] != div_wins[b]:
                swap = div_wins[b] > div_wins[a]
            elif conf_wins[a] != conf_wins[b]:
                swap = conf_wins[b] > conf_wins[a]
            else:
                swap = ratings[b] > ratings[a]
            if swap:
                ids[i], ids[i + 1] = b, a
        elif tie_len >= 3:
            sub = ids[i:j]

            def _mkey(ab_id: int) -> Tuple[int, float, float, float]:
                beat_all = True
                lost_all = True
                row = ab_id * 32
                for o in sub:
                    if o == ab_id:
                        continue
                    h_val = h2h[row + o]
                    if h_val <= 0:
                        beat_all = False
                    if h_val >= 0:
                        lost_all = False
                sweep = 1 if beat_all else (-1 if lost_all else 0)
                return (
                    sweep,
                    div_wins[ab_id] if is_division else 0.0,
                    conf_wins[ab_id],
                    ratings[ab_id],
                )

            sub.sort(key=_mkey, reverse=True)
            ids[i:j] = sub
        i = j
    return ids


def _seed_conference_fast(
    conf_idx: int,
    wins: List[float],
    div_wins: List[float],
    conf_wins: List[float],
    h2h: List[int],
    ratings: List[float],
    clinched_div: List[int],
    clinched_bye: List[int],
) -> List[int]:
    """Compute authentic 1..7 playoff seeds for AFC (0) or NFC (1)."""
    base_div = conf_idx * 4
    div_winners: List[int] = []
    non_winners: List[int] = []
    for d in range(4):
        s = (base_div + d) * 4
        grp = [s, s + 1, s + 2, s + 3]
        _sort_group_fast(grp, True, wins, div_wins, conf_wins, h2h, ratings)
        for idx_m, m in enumerate(grp):
            if clinched_div[m] and idx_m != 0:
                grp.pop(idx_m)
                grp.insert(0, m)
                break
        div_winners.append(grp[0])
        non_winners.extend(grp[1:])

    _sort_group_fast(div_winners, False, wins, div_wins, conf_wins, h2h, ratings)
    for idx_m, m in enumerate(div_winners):
        if clinched_bye[m] and idx_m != 0:
            div_winners.pop(idx_m)
            div_winners.insert(0, m)
            break

    _sort_group_fast(non_winners, False, wins, div_wins, conf_wins, h2h, ratings)
    return div_winners + non_winners[:3]


def derive_deterministic_seed(
    teams: Dict[str, Dict[str, Any]],
    rem_reg_games: List[Dict[str, Any]],
    playoff_state: Dict[str, Any],
) -> int:
    """
    Deterministic PRNG seed derived strictly from game/standing state (NOT wall-clock time).
    Guarantees bit-for-bit reproducible Monte Carlo outputs when no game result has changed!
    """
    sig_parts = [
        f"{ab}:{teams[ab]['wins']}-{teams[ab]['losses']}-{teams[ab]['ties']}:{teams[ab]['pf']}-{teams[ab]['pa']}"
        for ab in ID_TO_ABBR
    ]
    sig_parts.extend(g["gameId"] for g in rem_reg_games)
    for pg in playoff_state.get("completedPlayoffGames") or []:
        sig_parts.append(f"{pg['gameId']}:{pg['winner']}:{pg['awayScore']}-{pg['homeScore']}")
    digest = hashlib.sha256("|".join(sig_parts).encode("utf-8")).digest()
    return 20260000 + (int.from_bytes(digest[:4], "big") % 899_999)


def run_monte_carlo(
    teams: Dict[str, Dict[str, Any]],
    h2h_pairs: List[Tuple[str, str]],
    rem_reg_games: List[Dict[str, Any]],
    playoff_state: Dict[str, Any],
    n_trials: int = DEFAULT_TRIALS,
    seed: int = 20261226,
    overrides: Optional[Dict[str, str]] = None,
    rating_deltas: Optional[Dict[str, float]] = None,
    hfa_pts: float = HFA_PTS,
) -> Dict[str, Any]:
    """
    Run n_trials full simulations of all remaining regular-season games + the 14-team
    re-seeded NFL Playoffs (locking any completed playoff winners seamlessly!).
    """
    rng = random.Random(seed)
    rand = rng.random
    overrides = overrides or {}
    rating_deltas = rating_deltas or {}

    eff_ratings = [
        teams[ab]["rating"] + rating_deltas.get(ab, 0.0)
        for ab in ID_TO_ABBR
    ]
    base_wins = [teams[ab]["wins"] + 0.5 * teams[ab]["ties"] for ab in ID_TO_ABBR]
    base_conf_wins = [teams[ab]["confW"] + 0.5 * teams[ab]["confT"] for ab in ID_TO_ABBR]
    base_div_wins = [teams[ab]["divW"] + 0.5 * teams[ab]["divT"] for ab in ID_TO_ABBR]
    clinched_div = [1 if teams[ab]["clinchedDiv"] else 0 for ab in ID_TO_ABBR]
    clinched_bye = [1 if teams[ab]["clinchedBye"] else 0 for ab in ID_TO_ABBR]

    base_h2h = [0] * (N_TEAMS * N_TEAMS)
    for w_ab, l_ab in h2h_pairs:
        wi = ABBR_TO_ID.get(w_ab)
        li = ABBR_TO_ID.get(l_ab)
        if wi is not None and li is not None:
            base_h2h[wi * 32 + li] += 1
            base_h2h[li * 32 + wi] -= 1

    # Flat pairwise win-prob tables: home_p[home_id * 32 + away_id]
    home_p = [0.5] * (N_TEAMS * N_TEAMS)
    neutral_p = [0.5] * (N_TEAMS * N_TEAMS)
    for a in range(N_TEAMS):
        ra = eff_ratings[a]
        row = a * 32
        for b in range(N_TEAMS):
            if a != b:
                diff = ra - eff_ratings[b]
                home_p[row + b] = 1.0 / (1.0 + math.exp(-max(-40.0, min(40.0, (diff + hfa_pts) / LOGISTIC_SCALE_PTS))))
                neutral_p[row + b] = 1.0 / (1.0 + math.exp(-max(-40.0, min(40.0, diff / LOGISTIC_SCALE_PTS))))

    # Prepare remaining regular-season games as lightweight tuples
    # (away_id, home_id, p_home, ov_code, same_conf, same_div)
    # ov_code: 0=sim, 1=home, -1=away
    sim_reg_games: List[Tuple[int, int, float, int, bool, bool]] = []
    for g in rem_reg_games:
        ai = ABBR_TO_ID[g["away"]]
        hi = ABBR_TO_ID[g["home"]]
        p_h = home_p[hi * 32 + ai]
        ov = overrides.get(g["gameId"])
        ov_code = 1 if ov == "home" else (-1 if ov == "away" else 0)
        same_conf = TEAM_META[g["away"]]["confIdx"] == TEAM_META[g["home"]]["confIdx"]
        same_div = TEAM_META[g["away"]]["divIdx"] == TEAM_META[g["home"]]["divIdx"]
        sim_reg_games.append((ai, hi, p_h, ov_code, same_conf, same_div))

    # Build playoff lock maps from completed playoff games + user playoff overrides
    # Keyed by (round, frozenset({t1, t2})) -> winner_id AND by (round, conf) for CONF/SB
    locked_po_matchup: Dict[Tuple[str, int, int], int] = {}
    for pg in playoff_state.get("completedPlayoffGames") or []:
        r = pg["round"]
        ai = ABBR_TO_ID.get(pg["away"])
        hi = ABBR_TO_ID.get(pg["home"])
        wi = ABBR_TO_ID.get(pg["winner"])
        if ai is not None and hi is not None and wi is not None:
            locked_po_matchup[(r, hi, ai)] = wi
            locked_po_matchup[(r, ai, hi)] = wi

    # Also apply explicit overrides on scheduled playoff games (for live playoff leverage!)
    for pg in playoff_state.get("scheduledPlayoffGames") or []:
        ov = overrides.get(pg["gameId"])
        if ov in ("home", "away"):
            ai = ABBR_TO_ID.get(pg["away"])
            hi = ABBR_TO_ID.get(pg["home"])
            if ai is not None and hi is not None:
                wi = hi if ov == "home" else ai
                locked_po_matchup[(pg["round"], hi, ai)] = wi
                locked_po_matchup[(pg["round"], ai, hi)] = wi

    reg_complete = bool(playoff_state.get("regularSeasonComplete"))
    locked_afc_seeds = [ABBR_TO_ID[ab] for ab in (playoff_state.get("lockedSeeds", {}).get("AFC") or [])] if reg_complete else []
    locked_nfc_seeds = [ABBR_TO_ID[ab] for ab in (playoff_state.get("lockedSeeds", {}).get("NFC") or [])] if reg_complete else []

    make_playoffs = [0] * N_TEAMS
    seed_counts = [[0] * 8 for _ in range(N_TEAMS)]
    div_round = [0] * N_TEAMS
    conf_champ = [0] * N_TEAMS
    sb_appear = [0] * N_TEAMS
    sb_win = [0] * N_TEAMS
    total_wins_acc = [0.0] * N_TEAMS

    bills_wc_opp = [0] * N_TEAMS
    bills_div_opp = [0] * N_TEAMS
    bills_afccg_opp = [0] * N_TEAMS
    bills_sb_opp = [0] * N_TEAMS
    bills_sb_win_vs_opp = [0] * N_TEAMS

    n_reg = len(sim_reg_games)
    has_po_locks = bool(locked_po_matchup)

    for _ in range(n_trials):
        if not reg_complete:
            wins = base_wins[:]
            conf_wins = base_conf_wins[:]
            div_wins = base_div_wins[:]
            h2h = base_h2h[:]

            for ai, hi, p_h, ov_code, same_conf, same_div in sim_reg_games:
                u = rand()  # Always consume draw to keep CRN streams phase-locked!
                if ov_code == 1:
                    home_won = True
                elif ov_code == -1:
                    home_won = False
                else:
                    home_won = u < p_h

                if home_won:
                    wi, li = hi, ai
                else:
                    wi, li = ai, hi
                wins[wi] += 1.0
                if same_conf:
                    conf_wins[wi] += 1.0
                if same_div:
                    div_wins[wi] += 1.0
                h2h[wi * 32 + li] += 1
                h2h[li * 32 + wi] -= 1

            for idx_t in range(N_TEAMS):
                total_wins_acc[idx_t] += wins[idx_t]

            afc_seeds = _seed_conference_fast(0, wins, div_wins, conf_wins, h2h, eff_ratings, clinched_div, clinched_bye)
            nfc_seeds = _seed_conference_fast(1, wins, div_wins, conf_wins, h2h, eff_ratings, clinched_div, clinched_bye)
        else:
            for idx_t in range(N_TEAMS):
                total_wins_acc[idx_t] += base_wins[idx_t]
            afc_seeds = locked_afc_seeds
            nfc_seeds = locked_nfc_seeds

        for s_idx in range(7):
            ta = afc_seeds[s_idx]
            tn = nfc_seeds[s_idx]
            make_playoffs[ta] += 1
            seed_counts[ta][s_idx + 1] += 1
            make_playoffs[tn] += 1
            seed_counts[tn][s_idx + 1] += 1

        # Simulate AFC & NFC playoffs with authentic Divisional re-seeding + live round locking
        def _sim_conf(seeds: List[int], track_bills: bool) -> int:
            s1, s2, s3, s4, s5, s6, s7 = seeds

            # Wild Card
            if track_bills:
                if s2 == BUF_ID: bills_wc_opp[s7] += 1
                elif s7 == BUF_ID: bills_wc_opp[s2] += 1
                if s3 == BUF_ID: bills_wc_opp[s6] += 1
                elif s6 == BUF_ID: bills_wc_opp[s3] += 1
                if s4 == BUF_ID: bills_wc_opp[s5] += 1
                elif s5 == BUF_ID: bills_wc_opp[s4] += 1

            wc_w: List[Tuple[int, int]] = []
            for hs, ht, as_, at in ((2, s2, 7, s7), (3, s3, 6, s6), (4, s4, 5, s5)):
                u = rand()
                locked = locked_po_matchup.get(("WC", ht, at)) if has_po_locks else None
                if locked is not None:
                    wc_w.append((hs, ht) if locked == ht else (as_, at))
                elif u < home_p[ht * 32 + at]:
                    wc_w.append((hs, ht))
                else:
                    wc_w.append((as_, at))

            div_round[s1] += 1
            div_round[wc_w[0][1]] += 1
            div_round[wc_w[1][1]] += 1
            div_round[wc_w[2][1]] += 1

            # Authentic NFL Divisional re-seeding: #1 hosts lowest remaining seed
            wc_w.sort()
            d1h_s, d1h_t = 1, s1
            d1a_s, d1a_t = wc_w[2]
            d2h_s, d2h_t = wc_w[0]
            d2a_s, d2a_t = wc_w[1]

            if track_bills:
                if d1h_t == BUF_ID: bills_div_opp[d1a_t] += 1
                elif d1a_t == BUF_ID: bills_div_opp[d1h_t] += 1
                if d2h_t == BUF_ID: bills_div_opp[d2a_t] += 1
                elif d2a_t == BUF_ID: bills_div_opp[d2h_t] += 1

            div_w: List[Tuple[int, int]] = []
            for hs, ht, as_, at in ((d1h_s, d1h_t, d1a_s, d1a_t), (d2h_s, d2h_t, d2a_s, d2a_t)):
                u = rand()
                locked = locked_po_matchup.get(("DIV", ht, at)) if has_po_locks else None
                if locked is not None:
                    div_w.append((hs, ht) if locked == ht else (as_, at))
                elif u < home_p[ht * 32 + at]:
                    div_w.append((hs, ht))
                else:
                    div_w.append((as_, at))

            div_w.sort()
            cc_h = div_w[0][1]
            cc_a = div_w[1][1]
            conf_champ[cc_h] += 1
            conf_champ[cc_a] += 1
            if track_bills:
                if cc_h == BUF_ID: bills_afccg_opp[cc_a] += 1
                elif cc_a == BUF_ID: bills_afccg_opp[cc_h] += 1

            u = rand()
            locked_cc = locked_po_matchup.get(("CONF", cc_h, cc_a)) if has_po_locks else None
            if locked_cc is not None:
                champ = locked_cc
            else:
                champ = cc_h if u < home_p[cc_h * 32 + cc_a] else cc_a
            sb_appear[champ] += 1
            return champ

        afc_champ = _sim_conf(afc_seeds, True)
        nfc_champ = _sim_conf(nfc_seeds, False)

        if afc_champ == BUF_ID:
            bills_sb_opp[nfc_champ] += 1

        u_sb = rand()
        locked_sb = locked_po_matchup.get(("SB", afc_champ, nfc_champ)) if has_po_locks else None
        if locked_sb is not None:
            sb_winner = locked_sb
        else:
            sb_winner = afc_champ if u_sb < neutral_p[afc_champ * 32 + nfc_champ] else nfc_champ

        sb_win[sb_winner] += 1
        if afc_champ == BUF_ID and sb_winner == BUF_ID:
            bills_sb_win_vs_opp[nfc_champ] += 1

    inv = 100.0 / n_trials
    team_results: Dict[str, Dict[str, Any]] = {}
    for i, ab in enumerate(ID_TO_ABBR):
        t = teams[ab]
        team_results[ab] = {
            "abbr": ab,
            "name": t["name"],
            "conference": t["conference"],
            "division": t["division"],
            "currentRecord": t["record"],
            "pf": t["pf"],
            "pa": t["pa"],
            "pd": t["pd"],
            "srs": t["srs"],
            "sos": t["sos"],
            "pythWinPct": t["pythWinPct"],
            "rating": round(eff_ratings[i], 3),
            "elo": round(1500.0 + ELO_PER_PT * eff_ratings[i], 1),
            "avgWins": round(total_wins_acc[i] / n_trials, 2),
            "makePlayoffsPct": round(make_playoffs[i] * inv, 2),
            "seed1Pct": round(seed_counts[i][1] * inv, 2),
            "seedDistPct": {str(s): round(seed_counts[i][s] * inv, 2) for s in range(1, 8)},
            "divRoundPct": round(div_round[i] * inv, 2),
            "confChampPct": round(conf_champ[i] * inv, 2),
            "sbAppearPct": round(sb_appear[i] * inv, 2),
            "sbWinPct": round(sb_win[i] * inv, 2),
            "clinchedDiv": t["clinchedDiv"],
            "clinchedPlayoffs": t["clinchedPlayoffs"],
            "clinchedBye": t["clinchedBye"],
        }

    def _top_opps(counts: List[int], denom: int, limit: int = 8) -> List[Dict[str, Any]]:
        if denom == 0:
            return []
        items = sorted(
            [(ID_TO_ABBR[i], c) for i, c in enumerate(counts) if c > 0],
            key=lambda x: x[1],
            reverse=True,
        )[:limit]
        return [
            {
                "abbr": opp,
                "name": teams[opp]["name"],
                "probPct": round(cnt * inv, 2),
                "conditionalSharePct": round(100.0 * cnt / denom, 2),
            }
            for opp, cnt in items
        ]

    bills_sb_total = sb_appear[BUF_ID]
    sb_matchups: List[Dict[str, Any]] = []
    for opp_i, cnt in sorted([(i, c) for i, c in enumerate(bills_sb_opp) if c > 0], key=lambda x: x[1], reverse=True)[:8]:
        opp_ab = ID_TO_ABBR[opp_i]
        sb_matchups.append({
            "abbr": opp_ab,
            "name": teams[opp_ab]["name"],
            "matchupProbPct": round(cnt * inv, 2),
            "shareOfBillsSBsPct": round(100.0 * cnt / max(1, bills_sb_total), 2),
            "billsWinProbGivenMatchupPct": round(100.0 * neutral_p[BUF_ID * 32 + opp_i], 2),
            "simulatedWinRatePct": round(100.0 * bills_sb_win_vs_opp[opp_i] / max(1, cnt), 2),
        })

    return {
        "trials": n_trials,
        "teams": team_results,
        "billsPathBreakdown": {
            "wildCardOpponents": _top_opps(bills_wc_opp, sum(bills_wc_opp)),
            "divisionalOpponents": _top_opps(bills_div_opp, div_round[BUF_ID]),
            "afcChampOpponents": _top_opps(bills_afccg_opp, conf_champ[BUF_ID]),
            "superBowlOpponents": sb_matchups,
        },
    }


def compute_leverage_table(
    teams: Dict[str, Dict[str, Any]],
    h2h_pairs: List[Tuple[str, str]],
    rem_reg_games: List[Dict[str, Any]],
    playoff_state: Dict[str, Any],
    baseline_teams: Dict[str, Dict[str, Any]],
    base_seed: int,
    leverage_trials: int = LEVERAGE_TRIALS,
) -> List[Dict[str, Any]]:
    """
    Algorithmically identify the highest-leverage remaining games (regular season OR active playoffs)
    and compute exact paired CRN conditional swings on Buffalo's #1 Seed %, AFCCG %, SB App %, SB Win %.
    """
    season_phase = playoff_state["seasonPhase"]
    if season_phase == "complete":
        return []

    candidates: List[Dict[str, Any]] = []
    if season_phase == "regular":
        # Score remaining games by relevance to Buffalo's #1 seed & playoff bracket
        scored: List[Tuple[float, Dict[str, Any]]] = []
        for g in rem_reg_games:
            a, h = g["away"], g["home"]
            ta, th = baseline_teams[a], baseline_teams[h]
            is_buf = a == "BUF" or h == "BUF"
            # High priority: BUF games, AFC #1 seed challengers, AFC playoff contenders, top NFC SB threats
            afc_s1_interest = (
                (ta["seed1Pct"] if ta["conference"] == "AFC" and a != "BUF" else 0.0)
                + (th["seed1Pct"] if th["conference"] == "AFC" and h != "BUF" else 0.0)
            )
            afc_po_interest = (
                (ta["makePlayoffsPct"] if ta["conference"] == "AFC" else 0.0)
                + (th["makePlayoffsPct"] if th["conference"] == "AFC" else 0.0)
            )
            sb_interest = ta["sbWinPct"] + th["sbWinPct"]
            priority = (
                (1000.0 if is_buf else 0.0)
                + 25.0 * afc_s1_interest
                + 1.5 * sb_interest
                + 0.35 * afc_po_interest
                - 2.0 * g["week"]
            )
            if is_buf or afc_s1_interest > 0.05 or sb_interest >= 4.0 or afc_po_interest >= 110.0:
                scored.append((priority, g))
        scored.sort(key=lambda x: x[0], reverse=True)
        candidates = [g for _, g in scored[:12]]
    else:
        # Live playoffs: every scheduled unplayed playoff game is a leverage candidate!
        candidates = list(playoff_state.get("scheduledPlayoffGames") or [])

    rows: List[Dict[str, Any]] = []
    for idx, g in enumerate(candidates):
        gid = g["gameId"]
        away = g["away"]
        home = g["home"]
        is_neutral = bool(g.get("neutralSite")) or g.get("round") == "SB" or g.get("playoffRound") == "SB"
        hfa = 0.0 if is_neutral else HFA_PTS
        p_home = logistic_win_prob(teams[home]["rating"], teams[away]["rating"], hfa_a=hfa)
        p_away = 1.0 - p_home

        branch_seed = base_seed + 1000 + idx * 17
        res_away = run_monte_carlo(
            teams, h2h_pairs, rem_reg_games, playoff_state,
            n_trials=leverage_trials, seed=branch_seed, overrides={gid: "away"},
        )
        res_home = run_monte_carlo(
            teams, h2h_pairs, rem_reg_games, playoff_state,
            n_trials=leverage_trials, seed=branch_seed, overrides={gid: "home"},
        )

        b_away = res_away["teams"]["BUF"]
        b_home = res_home["teams"]["BUF"]

        if away == "BUF":
            buf_wants = "away"
        elif home == "BUF":
            buf_wants = "home"
        elif b_away["seed1Pct"] != b_home["seed1Pct"] and abs(b_away["seed1Pct"] - b_home["seed1Pct"]) >= 0.5:
            buf_wants = "away" if b_away["seed1Pct"] > b_home["seed1Pct"] else "home"
        else:
            buf_wants = "away" if b_away["sbWinPct"] >= b_home["sbWinPct"] else "home"

        fav_res = b_away if buf_wants == "away" else b_home
        unfav_res = b_home if buf_wants == "away" else b_away
        favorable_team = away if buf_wants == "away" else home
        unfavorable_team = home if buf_wants == "away" else away

        po_wk_map = {"WC": 19, "DIV": 20, "CONF": 21, "SB": 22}
        po_rnd = g.get("playoffRound") or g.get("round")
        rows.append({
            "gameId": gid,
            "week": g.get("week") if g.get("week") is not None else po_wk_map.get(str(po_rnd or "").upper(), 19),
            "seasonType": g.get("seasonType", 3 if season_phase == "playoffs" else 2),
            "playoffRound": po_rnd,
            "away": away,
            "home": home,
            "label": g["label"],
            "kickoffUtc": g.get("kickoffUtc"),
            "network": g.get("network"),
            "isBillsGame": away == "BUF" or home == "BUF",
            "awayWinProbPct": round(100.0 * p_away, 1),
            "homeWinProbPct": round(100.0 * p_home, 1),
            "billsRootFor": favorable_team,
            "ifAwayWins": {
                "billsSeed1Pct": b_away["seed1Pct"],
                "billsConfChampPct": b_away["confChampPct"],
                "billsSbAppearPct": b_away["sbAppearPct"],
                "billsSbWinPct": b_away["sbWinPct"],
            },
            "ifHomeWins": {
                "billsSeed1Pct": b_home["seed1Pct"],
                "billsConfChampPct": b_home["confChampPct"],
                "billsSbAppearPct": b_home["sbAppearPct"],
                "billsSbWinPct": b_home["sbWinPct"],
            },
            "swing": {
                "seed1DeltaPct": round(fav_res["seed1Pct"] - unfav_res["seed1Pct"], 2),
                "confChampDeltaPct": round(fav_res["confChampPct"] - unfav_res["confChampPct"], 2),
                "sbAppearDeltaPct": round(fav_res["sbAppearPct"] - unfav_res["sbAppearPct"], 2),
                "sbWinDeltaPct": round(fav_res["sbWinPct"] - unfav_res["sbWinPct"], 2),
            },
            "favorableOutcome": f"{favorable_team} wins",
            "unfavorableOutcome": f"{unfavorable_team} wins",
            "trialsPerBranch": leverage_trials,
            "commonRandomNumbers": True,
        })

    rows.sort(
        key=lambda r: (
            abs(r["swing"]["sbWinDeltaPct"]),
            abs(r["swing"]["seed1DeltaPct"]),
            1.0 if r["isBillsGame"] else 0.0,
        ),
        reverse=True,
    )
    return rows[:9]


def compute_sensitivity_grid(
    teams: Dict[str, Dict[str, Any]],
    h2h_pairs: List[Tuple[str, str]],
    rem_reg_games: List[Dict[str, Any]],
    playoff_state: Dict[str, Any],
    base_seed: int,
    trials: int = SENSITIVITY_TRIALS,
) -> List[Dict[str, Any]]:
    grid: List[Dict[str, Any]] = []
    for delta in (-4.0, -2.0, -1.0, 0.0, 1.0, 1.5, 2.0, 4.0):
        res = run_monte_carlo(
            teams, h2h_pairs, rem_reg_games, playoff_state,
            n_trials=trials, seed=base_seed + 777, rating_deltas={"BUF": delta},
        )
        b = res["teams"]["BUF"]
        grid.append({
            "billsRatingDeltaPts": delta,
            "effectiveRating": b["rating"],
            "effectiveElo": b["elo"],
            "seed1Pct": b["seed1Pct"],
            "confChampPct": b["confChampPct"],
            "sbAppearPct": b["sbAppearPct"],
            "sbWinPct": b["sbWinPct"],
        })
    return grid


def run_retrospective_calibration(
    teams: Dict[str, Dict[str, Any]],
    bills_schedule: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Dynamic N-game In-Sample + Leave-One-Game-Out (LOO) Brier & LogLoss check across all completed Bills games."""
    completed = [
        g for g in bills_schedule
        if g.get("status") == "final"
        and not g.get("isPlayoff")
        and is_canonical_team(g.get("opponentAbbr"))
        and g.get("billsScore") is not None
        and g.get("oppScore") is not None
    ]
    if not completed:
        raise UpdaterError("No completed Bills games found for calibration.")

    def _raw_rating_from_totals(gp: int, pf: float, pa: float, w: float, t_ties: int, sos: float) -> float:
        gp_safe = max(1, gp)
        pf_safe = max(1.0, pf)
        pa_safe = max(1.0, pa)
        mov = (pf_safe - pa_safe) / gp_safe
        srs_adj = SRS_SHRINKAGE * (mov + sos)
        pyth_pct = (pf_safe ** PYTH_EXP) / ((pf_safe ** PYTH_EXP) + (pa_safe ** PYTH_EXP))
        pyth_spread = logit_to_spread(pyth_pct) + 0.5 * sos
        sm_w = (w + 0.5 * t_ties + 0.5 * RECORD_PRIOR_GAMES) / (gp_safe + RECORD_PRIOR_GAMES)
        rec_spread = logit_to_spread(sm_w) + 0.5 * sos
        return W_SRS * srs_adj + W_PYTH * pyth_spread + W_REC * rec_spread

    raw_means = [
        _raw_rating_from_totals(t["gp"], t["pf"], t["pa"], t["wins"], t["ties"], t["sos"])
        for t in teams.values()
    ]
    league_mean_raw = sum(raw_means) / len(raw_means)

    games_eval: List[Dict[str, Any]] = []
    brier_in_sum = logloss_in_sum = exp_wins_in = 0.0
    brier_loo_sum = logloss_loo_sum = exp_wins_loo = 0.0
    correct_in = correct_loo = 0
    epa_off_sum = epa_def_sum = 0.0
    epa_games_count = 0

    for g in completed:
        opp = norm_abbr(g["opponentAbbr"])
        is_home = g.get("location") == "home"
        hfa_buf = HFA_PTS if is_home else (-HFA_PTS if g.get("location") == "away" else 0.0)
        res_str = str(g.get("result") or "")
        y = 1.0 if res_str == "W" else (0.5 if res_str == "T" else 0.0)
        b_pts = int(g["billsScore"])
        o_pts = int(g["oppScore"])

        p_in = max(1e-6, min(1.0 - 1e-6, logistic_win_prob(teams["BUF"]["rating"], teams[opp]["rating"], hfa_a=hfa_buf)))
        brier_in = (p_in - y) ** 2
        ll_in = -(y * math.log(p_in) + (1.0 - y) * math.log(1.0 - p_in))
        brier_in_sum += brier_in
        logloss_in_sum += ll_in
        exp_wins_in += p_in
        if (p_in >= 0.5 and y >= 0.5) or (p_in < 0.5 and y < 0.5):
            correct_in += 1

        tb = teams["BUF"]
        to = teams[opp]
        sub_wb = 1 if y == 1.0 else 0
        sub_wo = 1 if y == 0.0 else 0
        sub_tb = 1 if y == 0.5 else 0
        r_buf_loo = _raw_rating_from_totals(
            tb["gp"] - 1, tb["pf"] - b_pts, tb["pa"] - o_pts, tb["wins"] - sub_wb, tb["ties"] - sub_tb, tb["sos"]
        ) - league_mean_raw
        r_opp_loo = _raw_rating_from_totals(
            to["gp"] - 1, to["pf"] - o_pts, to["pa"] - b_pts, to["wins"] - sub_wo, to["ties"] - sub_tb, to["sos"]
        ) - league_mean_raw

        p_loo = max(1e-6, min(1.0 - 1e-6, logistic_win_prob(r_buf_loo, r_opp_loo, hfa_a=hfa_buf)))
        brier_loo = (p_loo - y) ** 2
        ll_loo = -(y * math.log(p_loo) + (1.0 - y) * math.log(1.0 - p_loo))
        brier_loo_sum += brier_loo
        logloss_loo_sum += ll_loo
        exp_wins_loo += p_loo
        if (p_loo >= 0.5 and y >= 0.5) or (p_loo < 0.5 and y < 0.5):
            correct_loo += 1

        box = g.get("boxScore") or {}
        e_off = box.get("epaOffense")
        e_def = box.get("epaDefense")
        if isinstance(e_off, (int, float)) and isinstance(e_def, (int, float)):
            epa_off_sum += float(e_off)
            epa_def_sum += float(e_def)
            epa_games_count += 1
            epa_net: Optional[float] = round(float(e_off) + float(e_def), 2)
        else:
            epa_net = None

        games_eval.append({
            "week": g["week"],
            "opponent": opp,
            "location": g.get("location"),
            "score": f"{b_pts}-{o_pts}",
            "result": res_str,
            "margin": b_pts - o_pts,
            "inSampleWinProbPct": round(100.0 * p_in, 1),
            "looWinProbPct": round(100.0 * p_loo, 1),
            "brierInSample": round(brier_in, 4),
            "brierLOO": round(brier_loo, 4),
            "epaOffense": e_off if isinstance(e_off, (int, float)) else 0.0,
            "epaDefense": e_def if isinstance(e_def, (int, float)) else 0.0,
            "epaNet": epa_net if epa_net is not None else 0.0,
        })

    n = len(completed)
    actual_wins = sum(1 for g in completed if g.get("result") == "W")
    actual_ties = sum(1 for g in completed if g.get("result") == "T")
    actual_losses = n - actual_wins - actual_ties
    epa_denom = max(1, epa_games_count)

    return {
        "gamesEvaluated": n,
        "actualRecord": format_record(actual_wins, actual_losses, actual_ties),
        "actualWins": actual_wins,
        "coinFlipBrierBaseline": 0.25,
        "coinFlipLogLossBaseline": round(math.log(2.0), 4),
        "inSampleMetrics": {
            "label": f"In-Sample Retrospective ({n} Completed 2026 Bills Games)",
            "brierScore": round(brier_in_sum / n, 4),
            "brierSkillScoreVsCoinFlip": round(1.0 - (brier_in_sum / n) / 0.25, 4),
            "logLoss": round(logloss_in_sum / n, 4),
            "expectedWins": round(exp_wins_in, 2),
            "winsAboveExpected": round(actual_wins + 0.5 * actual_ties - exp_wins_in, 2),
            "accuracy": f"{correct_in}/{n}",
            "accuracyPct": round(100.0 * correct_in / n, 1),
        },
        "leaveOneOutMetrics": {
            "label": f"Leave-One-Game-Out (LOO) De-Leaked Rating Check ({n} Games)",
            "brierScore": round(brier_loo_sum / n, 4),
            "brierSkillScoreVsCoinFlip": round(1.0 - (brier_loo_sum / n) / 0.25, 4),
            "logLoss": round(logloss_loo_sum / n, 4),
            "expectedWins": round(exp_wins_loo, 2),
            "winsAboveExpected": round(actual_wins + 0.5 * actual_ties - exp_wins_loo, 2),
            "accuracy": f"{correct_loo}/{n}",
            "accuracyPct": round(100.0 * correct_loo / n, 1),
        },
        "billsVerifiedEpaAudit": {
            "gamesWithEpa": epa_games_count,
            "totalOffenseEpa": round(epa_off_sum, 2),
            "totalDefenseEpa": round(epa_def_sum, 2),
            "totalNetEpa": round(epa_off_sum + epa_def_sum, 2),
            "offenseEpaPerGame": round(epa_off_sum / epa_denom, 2),
            "defenseEpaPerGame": round(epa_def_sum / epa_denom, 2),
            "netEpaPerGame": round((epa_off_sum + epa_def_sum) / epa_denom, 2),
        },
        "epistemicNote": (
            f"Automatically recomputed across all {n} completed 2026 regular-season Bills games. "
            "Leave-One-Game-Out (LOO) strips each game's points and W/L from both Buffalo and its opponent before scoring."
        ),
        "games": games_eval,
    }


def compute_bills_clinch_status(
    teams: Dict[str, Dict[str, Any]],
    h2h_pairs: List[Tuple[str, str]],
    rem_reg_games: List[Dict[str, Any]],
    baseline_teams: Dict[str, Dict[str, Any]],
    playoff_state: Dict[str, Any],
) -> Dict[str, Any]:
    """Deterministically compute AFC #1 Seed clinch status, magic number, and live clinch trigger."""
    buf = teams["BUF"]
    rem_by_team: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for g in rem_reg_games:
        rem_by_team[g["away"]].append(g)
        rem_by_team[g["home"]].append(g)

    h2h_net: Dict[Tuple[str, str], int] = defaultdict(int)
    for w_ab, l_ab in h2h_pairs:
        h2h_net[(w_ab, l_ab)] += 1
        h2h_net[(l_ab, w_ab)] -= 1

    buf_w = buf["wins"] + 0.5 * buf["ties"]
    buf_rem = len(rem_by_team["BUF"])
    buf_max_w = buf_w + buf_rem

    challengers: List[Dict[str, Any]] = []
    max_magic = 0

    for ab, t in teams.items():
        if t["conference"] != "AFC" or ab == "BUF":
            continue
        x_w = t["wins"] + 0.5 * t["ties"]
        x_rem = len(rem_by_team[ab])
        x_max_w = x_w + x_rem

        if x_max_w < buf_w:
            continue

        # Check if X can beat BUF on tiebreaker when tied at x_max_w == buf_w
        h2h_buf_over_x = h2h_net.get(("BUF", ab), 0)
        x_plays_buf = any(g["away"] == "BUF" or g["home"] == "BUF" for g in rem_by_team[ab])
        if x_max_w == buf_w and h2h_buf_over_x > 0 and not x_plays_buf:
            # BUF already beat X head-to-head (e.g., DEN 11-4 after Wk 16 loss to BUF!)
            continue

        need_to_pass = int(math.ceil(x_max_w - buf_w))
        # Need 1 extra unless BUF definitely owns H2H tiebreaker
        buf_owns_h2h = h2h_buf_over_x > 0 and not x_plays_buf
        magic_vs_x = need_to_pass if buf_owns_h2h else (need_to_pass + 1)
        if magic_vs_x > max_magic:
            max_magic = magic_vs_x

        challengers.append({
            "abbr": ab,
            "name": t["name"],
            "record": t["record"],
            "maxWins": int(x_max_w),
            "seed1Pct": baseline_teams[ab]["seed1Pct"],
            "nextGame": rem_by_team[ab][0]["gameId"] if rem_by_team[ab] else None,
            "nextGameLabel": rem_by_team[ab][0]["label"] if rem_by_team[ab] else None,
            "nextGameKickoffUtc": rem_by_team[ab][0]["kickoffUtc"] if rem_by_team[ab] else None,
            "nextGameNetwork": rem_by_team[ab][0]["network"] if rem_by_team[ab] else None,
        })

    challengers.sort(key=lambda c: (c["seed1Pct"], c["maxWins"]), reverse=True)

    if playoff_state["regularSeasonComplete"]:
        seed1_clinched = (playoff_state["lockedSeeds"]["AFC"][0] == "BUF") if playoff_state["lockedSeeds"]["AFC"] else False
        magic_num = 0 if seed1_clinched else None
    else:
        seed1_clinched = bool(buf["clinchedBye"]) or (len(challengers) == 0 and buf["espnSeed"] == 1)
        magic_num = 0 if seed1_clinched else max(1, max_magic)

    next_trigger_game = None
    if seed1_clinched:
        headline = "AFC #1 SEED & FIRST-ROUND BYE CLINCHED"
        detail = (
            "Buffalo has locked up the AFC No. 1 seed (first since 1993) and home-field advantage "
            "throughout the AFC Playoffs at New Highmark Stadium."
        )
    elif magic_num == 1 and len(challengers) == 1:
        ch = challengers[0]
        next_trigger_game = ch["nextGame"]
        headline = f"MAGIC NUMBER: 1 — CLINCH WATCH ({ch['nextGameLabel'] or ch['abbr']})"
        detail = (
            f"Sole remaining AFC #1 challenger is {ch['abbr']} ({ch['record']}). "
            f"Buffalo clinches the AFC #1 seed with ANY 1 Bills win/tie OR {ch['abbr']} loss/tie "
            f"(earliest trigger: {ch['nextGameLabel']} on {ch['nextGameNetwork']})."
        )
    elif challengers:
        ch_list = ", ".join(f"{c['abbr']} ({c['record']})" for c in challengers[:3])
        headline = f"AFC #{buf['espnSeed']} SEED — MAGIC NUMBER: {magic_num}"
        detail = f"Bills ({buf['record']}) chasing AFC #1 seed ahead of {ch_list}."
    else:
        headline = f"AFC #{buf['espnSeed']} SEED ({buf['record']})"
        detail = f"Buffalo sits at {buf['record']} in the AFC playoff picture."

    return {
        "billsRecord": buf["record"],
        "billsAfcSeed": buf["espnSeed"],
        "billsAfcEastClinched": buf["clinchedDiv"],
        "billsPlayoffsClinched": buf["clinchedPlayoffs"],
        "billsSeed1Clinched": seed1_clinched,
        "magicNumberSeed1": magic_num,
        "billsSeed1Pct": baseline_teams["BUF"]["seed1Pct"],
        "soleChallengers": challengers,
        "nextClinchTriggerGameId": next_trigger_game,
        "clinchHeadline": headline,
        "clinchDetail": detail,
    }


# ---------------------------------------------------------------------------
# 5. Curated-Preserving Payload Builders (BILLS_DATA, SIM_VERIFIED, ENGINE_STATE)
# ---------------------------------------------------------------------------
def _apply_live_athlete_stats(roster: Dict[str, Any], bundle: Dict[str, Any], buf_gp: int) -> None:
    """Update numeric player totals from ESPN Core Athlete Stats or curated snapshot while preserving notes."""
    roster["statsThroughGames"] = buf_gp

    # Option 1: Curated snapshot updatedStarStats
    snap = bundle.get("snapshotExtras")
    if snap and isinstance(snap.get("updatedStarStats"), dict):
        stars = snap["updatedStarStats"].get("keyBillsStars") or {}
        extra_def = stars.get("additionalDefendersAndSpecialists") or {}
        flat_stars: Dict[str, Dict[str, Any]] = {}
        for k, v in stars.items():
            if isinstance(v, dict) and k != "additionalDefendersAndSpecialists":
                flat_stars[k.lower().replace(".", "")] = v
        for k, v in extra_def.items():
            if isinstance(v, dict):
                flat_stars[k.lower().replace(".", "")] = v

        def _match_snap(name: str) -> Optional[Dict[str, Any]]:
            key = name.lower().replace(".", "")
            if key in flat_stars:
                return flat_stars[key]
            for sk, sv in flat_stars.items():
                if sk.startswith(key) or key.startswith(sk):
                    return sv
            return None

        for group in ("offense", "defense", "specialTeams"):
            for p in roster.get(group) or []:
                m = _match_snap(p.get("name", ""))
                if not m:
                    continue
                if m.get("games"):
                    p["games"] = safe_int(m["games"])
                st = p.setdefault("stats", {})
                mapping = {
                    "completions": "completions",
                    "attempts": "attempts",
                    "compPct": "compPct",
                    "passYards": "passingYards",
                    "passTD": "passingTds",
                    "interceptions": "interceptions",
                    "passerRating": "passerRating",
                    "rushAttempts": "rushingAttempts",
                    "rushYards": "rushingYards",
                    "rushAvg": "yardsPerRush",
                    "rushTD": "rushingTds",
                    "totalTD": "totalTds",
                    "receptions": "receptions",
                    "targets": "targets",
                    "recYards": "receivingYards",
                    "yardsPerRec": "yardsPerRec",
                    "recTD": "receivingTds",
                    "scrimmageYards": "scrimmageYards",
                    "tackles": "totalTackles",
                    "solo": "soloTackles",
                    "sacks": "sacks",
                    "tfl": "tfl",
                    "passesDefended": "passesDefended",
                    "forcedFumbles": "forcedFumbles",
                    "fumbleRecoveries": "fumbleRecoveries",
                    "fgMade": "fgMade",
                    "fgAtt": "fgAtt",
                    "fgPct": "fgPct",
                    "punts": "punts",
                    "avg": "grossAvg",
                    "netAvg": "netAvg",
                    "inside20": "inside20",
                    "kickReturns": "kickReturns",
                    "kickReturnYards": "kickReturnYards",
                    "kickReturnAvg": "krAvg",
                    "puntReturns": "puntReturns",
                    "puntReturnAvg": "prAvg",
                }
                for dst_k, src_k in mapping.items():
                    if dst_k in st and m.get(src_k) is not None:
                        val = m[src_k]
                        st[dst_k] = round(val, 1) if isinstance(val, float) else val
                # Refresh Greg Rousseau injury status after Christmas Day return
                if p.get("name") == "Greg Rousseau" and "injuryStatus" in p:
                    p["injuryStatus"] = "ACTIVE — Returned Christmas Day @ DEN after 2-game knee absence."
        return

    # Option 2: Live ESPN Core Athlete Stats API
    ath_raw = bundle.get("athleteStats") or {}
    if not ath_raw:
        return

    def _extract_ath_map(raw_obj: Dict[str, Any]) -> Dict[str, Dict[str, float]]:
        out: Dict[str, Dict[str, float]] = {}
        for cat in (raw_obj.get("splits") or {}).get("categories") or []:
            cname = str(cat.get("name") or "")
            out[cname] = {
                str(s.get("name")): safe_float(s.get("value"))
                for s in (cat.get("stats") or [])
                if isinstance(s, dict)
            }
        return out

    for group in ("offense", "defense", "specialTeams"):
        for p in roster.get(group) or []:
            aid = BILLS_ATHLETE_ESPN_IDS.get(p.get("name", ""))
            if not aid or aid not in ath_raw:
                continue
            cmap = _extract_ath_map(ath_raw[aid])
            gen = cmap.get("general") or {}
            pas = cmap.get("passing") or {}
            rsh = cmap.get("rushing") or {}
            rec = cmap.get("receiving") or {}
            dfn = cmap.get("defensive") or {}
            dint = cmap.get("defensiveInterceptions") or {}
            kck = cmap.get("kicking") or {}
            pnt = cmap.get("punting") or {}
            ret = cmap.get("returning") or {}

            gp = int(round(gen.get("gamesPlayed", 0)))
            if gp > 0:
                p["games"] = gp
            st = p.setdefault("stats", {})

            if p.get("pos") == "QB":
                if pas.get("passingAttempts", 0) > 0:
                    st["completions"] = int(round(pas.get("completions", st.get("completions", 0))))
                    st["attempts"] = int(round(pas.get("passingAttempts", st.get("attempts", 0))))
                    st["compPct"] = round(pas.get("completionPct", st.get("compPct", 0.0)), 1)
                    st["passYards"] = int(round(pas.get("passingYards", st.get("passYards", 0))))
                    st["passTD"] = int(round(pas.get("passingTouchdowns", st.get("passTD", 0))))
                    st["interceptions"] = int(round(pas.get("interceptions", st.get("interceptions", 0))))
                    st["passerRating"] = round(pas.get("QBRating", st.get("passerRating", 0.0)), 1)
                if rsh.get("rushingAttempts", 0) > 0:
                    st["rushAttempts"] = int(round(rsh.get("rushingAttempts", st.get("rushAttempts", 0))))
                    st["rushYards"] = int(round(rsh.get("rushingYards", st.get("rushYards", 0))))
                    st["rushAvg"] = round(rsh.get("yardsPerRushAttempt", st.get("rushAvg", 0.0)), 1)
                    st["rushTD"] = int(round(rsh.get("rushingTouchdowns", st.get("rushTD", 0))))
                st["totalTD"] = int(st.get("passTD", 0)) + int(st.get("rushTD", 0))
            elif p.get("pos") == "RB":
                if rsh.get("rushingAttempts", 0) > 0:
                    st["rushAttempts"] = int(round(rsh.get("rushingAttempts", st.get("rushAttempts", 0))))
                    st["rushYards"] = int(round(rsh.get("rushingYards", st.get("rushYards", 0))))
                    if "rushAvg" in st:
                        st["rushAvg"] = round(rsh.get("yardsPerRushAttempt", st.get("rushAvg", 0.0)), 1)
                    if "rushYardsPerGame" in st and gp > 0:
                        st["rushYardsPerGame"] = round(st["rushYards"] / gp, 1)
                    if "rushTD" in st:
                        st["rushTD"] = int(round(rsh.get("rushingTouchdowns", st.get("rushTD", 0))))
                if rec.get("receptions", 0) > 0:
                    if "receptions" in st:
                        st["receptions"] = int(round(rec.get("receptions", st.get("receptions", 0))))
                    if "recYards" in st:
                        st["recYards"] = int(round(rec.get("receivingYards", st.get("recYards", 0))))
                    if "recTD" in st:
                        st["recTD"] = int(round(rec.get("receivingTouchdowns", st.get("recTD", 0))))
                if "scrimmageYards" in st:
                    st["scrimmageYards"] = int(st.get("rushYards", 0)) + int(st.get("recYards", 0))
                if "totalTD" in st:
                    st["totalTD"] = int(st.get("rushTD", 0)) + int(st.get("recTD", 0))
            elif p.get("pos") in ("WR", "TE"):
                if rec.get("receptions", 0) > 0:
                    st["receptions"] = int(round(rec.get("receptions", st.get("receptions", 0))))
                    if "targets" in st and rec.get("receivingTargets", 0) > 0:
                        st["targets"] = int(round(rec.get("receivingTargets", st.get("targets", 0))))
                    st["recYards"] = int(round(rec.get("receivingYards", st.get("recYards", 0))))
                    if "yardsPerRec" in st:
                        st["yardsPerRec"] = round(rec.get("yardsPerReception", st.get("yardsPerRec", 0.0)), 1)
                    if "recTD" in st:
                        st["recTD"] = int(round(rec.get("receivingTouchdowns", st.get("recTD", 0))))
            elif group == "defense":
                if dfn.get("totalTackles", 0) > 0:
                    st["tackles"] = int(round(dfn.get("totalTackles", st.get("tackles", 0))))
                if "solo" in st and dfn.get("soloTackles", 0) > 0:
                    st["solo"] = int(round(dfn.get("soloTackles", st.get("solo", 0))))
                if "assist" in st and dfn.get("assistTackles", 0) > 0:
                    st["assist"] = int(round(dfn.get("assistTackles", st.get("assist", 0))))
                if "sacks" in st:
                    st["sacks"] = round(dfn.get("sacks", st.get("sacks", 0.0)), 1)
                if "tfl" in st:
                    st["tfl"] = int(round(dfn.get("tacklesForLoss", st.get("tfl", 0))))
                if "passesDefended" in st:
                    st["passesDefended"] = int(round(dfn.get("passesDefended", st.get("passesDefended", 0))))
                if "interceptions" in st:
                    st["interceptions"] = int(round(dint.get("interceptions", st.get("interceptions", 0))))
                if "forcedFumbles" in st:
                    st["forcedFumbles"] = int(round(gen.get("fumblesForced", st.get("forcedFumbles", 0))))
                if "fumbleRecoveries" in st:
                    st["fumbleRecoveries"] = int(round(gen.get("fumblesRecovered", st.get("fumbleRecoveries", 0))))
                if p.get("name") == "Greg Rousseau" and gp >= 13 and "injuryStatus" in p:
                    p["injuryStatus"] = "ACTIVE — Returned Christmas Day @ DEN after 2-game knee absence."
            elif p.get("pos") == "K":
                if kck.get("fieldGoalAttempts", 0) > 0:
                    st["fgMade"] = int(round(kck.get("fieldGoalsMade", st.get("fgMade", 0))))
                    st["fgAtt"] = int(round(kck.get("fieldGoalAttempts", st.get("fgAtt", 0))))
                    st["fgPct"] = round(kck.get("fieldGoalPct", st.get("fgPct", 0.0)), 1)
            elif p.get("pos") == "P":
                if pnt.get("punts", 0) > 0:
                    st["punts"] = int(round(pnt.get("punts", st.get("punts", 0))))
                    if "avg" in st:
                        st["avg"] = round(pnt.get("grossAvgPuntYards", st.get("avg", 0.0)), 1)
                    if "netAvg" in st and pnt.get("netAvgPuntYards", 0) > 0:
                        st["netAvg"] = round(pnt.get("netAvgPuntYards", st.get("netAvg", 0.0)), 1)
            elif p.get("pos") == "WR/RET":
                if ret.get("kickReturns", 0) > 0:
                    st["kickReturns"] = int(round(ret.get("kickReturns", st.get("kickReturns", 0))))
                    st["kickReturnYards"] = int(round(ret.get("kickReturnYards", st.get("kickReturnYards", 0))))
                    st["kickReturnAvg"] = round(ret.get("yardsPerKickReturn", st.get("kickReturnAvg", 0.0)), 1)
                if ret.get("puntReturns", 0) > 0:
                    st["puntReturns"] = int(round(ret.get("puntReturns", st.get("puntReturns", 0))))
                    st["puntReturnAvg"] = round(ret.get("yardsPerPuntReturn", st.get("puntReturnAvg", 0.0)), 1)


PO_ROUND_WEEK = {"WC": 19, "DIV": 20, "CONF": 21, "SB": 22}


def compute_current_week(rem_reg_games: List[Dict[str, Any]], playoff_state: Dict[str, Any]) -> int:
    """Compute canonical current NFL week across regular season (1..18) and playoffs (19..22)."""
    if rem_reg_games:
        return min(g["week"] for g in rem_reg_games)
    if playoff_state.get("superBowlWinner"):
        return 22
    sched_po = playoff_state.get("scheduledPlayoffGames") or []
    if sched_po:
        return min(PO_ROUND_WEEK.get(str(pg.get("round") or "").upper(), 19) for pg in sched_po)
    comp_po = playoff_state.get("completedPlayoffGames") or []
    by_rnd: Dict[str, int] = defaultdict(int)
    for pg in comp_po:
        by_rnd[str(pg.get("round") or "").upper()] += 1
    if by_rnd["SB"] >= 1 or by_rnd["CONF"] >= 2:
        return 22
    if by_rnd["DIV"] >= 4:
        return 21
    if by_rnd["WC"] >= 6:
        return 20
    return 19


def merge_bills_data(
    existing_data: Dict[str, Any],
    bundle: Dict[str, Any],
    teams: Dict[str, Dict[str, Any]],
    baseline: Dict[str, Any],
    clinch_status: Dict[str, Any],
    playoff_state: Dict[str, Any],
    now_utc: str,
) -> Dict[str, Any]:
    """
    Merge live ESPN scores, standings, stats, nextGame & schedule updates onto existing
    `window.__BILLS_DATA__` while strictly preserving curated editorial richness.
    """
    data = copy.deepcopy(existing_data)
    buf = teams["BUF"]
    buf_sim = baseline["teams"]["BUF"]
    rem_reg = [g for g in bundle["regGames"] if not g["completed"]]
    comp_reg = [g for g in bundle["regGames"] if g["completed"]]

    # 1. Update schedule (preserve curated Wk 1..16 editorial copy, enrich newly final & playoff games)
    old_sched = data.get("schedule") or []
    old_by_key: Dict[Tuple[int, int], Dict[str, Any]] = {}
    for g in old_sched:
        st = 3 if g.get("isPlayoff") else 2
        old_by_key[(st, safe_int(g.get("week")))] = g

    reg_buf_by_wk: Dict[int, Dict[str, Any]] = {}
    for g in bundle["regGames"]:
        if g["away"] == "BUF" or g["home"] == "BUF":
            reg_buf_by_wk[g["week"]] = g

    new_schedule: List[Dict[str, Any]] = []
    running_w = running_l = running_t = 0

    for wk in range(1, 19):
        old_g = old_by_key.get((2, wk))
        live_g = reg_buf_by_wk.get(wk)

        if live_g is None:
            # Bye week
            if old_g:
                entry = copy.deepcopy(old_g)
                entry["recordAfter"] = format_record(running_w, running_l, running_t)
                new_schedule.append(entry)
            else:
                new_schedule.append({
                    "week": wk,
                    "date": "",
                    "day": "Sun",
                    "timeET": "BYE",
                    "opponent": "BYE WEEK",
                    "opponentAbbr": "BYE",
                    "location": "bye",
                    "venue": "Orchard Park, NY",
                    "network": "—",
                    "status": "bye",
                    "result": None,
                    "overtime": False,
                    "billsScore": None,
                    "oppScore": None,
                    "recordAfter": format_record(running_w, running_l, running_t),
                    "headline": f"Week {wk} Bye",
                    "summary": "",
                    "quarters": None,
                    "boxScore": None,
                    "topPerformers": [],
                    "tags": ["bye"],
                })
            continue

        is_home = live_g["home"] == "BUF"
        opp_ab = live_g["away"] if is_home else live_g["home"]
        date_et, day_et, time_et = utc_to_et_parts(live_g["kickoffUtc"])
        summ = (bundle.get("billsSummaries") or {}).get(live_g["espnEventId"])

        was_final_curated = bool(old_g and old_g.get("status") == "final")
        entry = copy.deepcopy(old_g) if old_g else {}

        entry["week"] = wk
        entry["isPlayoff"] = False
        entry["seasonType"] = 2
        entry["gameId"] = live_g["gameId"]
        if live_g["espnEventId"]:
            entry["espnEventId"] = live_g["espnEventId"]
        if live_g["kickoffUtc"]:
            entry["kickoffUtc"] = live_g["kickoffUtc"]
        if date_et and (not entry.get("date") or not was_final_curated):
            entry["date"] = date_et
            entry["day"] = day_et
        if time_et and (not entry.get("timeET") or entry.get("timeET") == "TBD" or not was_final_curated):
            entry["timeET"] = time_et
        entry["opponent"] = TEAM_META[opp_ab]["name"]
        entry["opponentAbbr"] = opp_ab
        entry["location"] = "home" if is_home else "away"
        if not entry.get("venue") and live_g["venue"]:
            entry["venue"] = live_g["venue"]
        if live_g["network"] and live_g["network"] != "TBD":
            entry["network"] = live_g["network"]
        elif not entry.get("network"):
            entry["network"] = "TBD"

        if live_g["completed"]:
            b_sc = int(live_g["homeScore"] if is_home else live_g["awayScore"])
            o_sc = int(live_g["awayScore"] if is_home else live_g["homeScore"])
            res = "W" if b_sc > o_sc else ("L" if b_sc < o_sc else "T")
            if res == "W":
                running_w += 1
            elif res == "L":
                running_l += 1
            else:
                running_t += 1

            entry["status"] = "final"
            entry["result"] = res
            entry["overtime"] = bool(live_g["overtime"])
            entry["billsScore"] = b_sc
            entry["oppScore"] = o_sc
            entry["recordAfter"] = format_record(running_w, running_l, running_t)

            # Quarters (prefer existing non-null, else summary, else scoreboard linescores)
            if entry.get("quarters") is None:
                if summ and summ.get("quarters"):
                    entry["quarters"] = summ["quarters"]
                elif live_g["awayLinescores"] and live_g["homeLinescores"]:
                    b_ls = live_g["homeLinescores"] if is_home else live_g["awayLinescores"]
                    o_ls = live_g["awayLinescores"] if is_home else live_g["homeLinescores"]
                    entry["quarters"] = {"bills": b_ls, "opp": o_ls, "estimated": False}

            # Box score (preserve curated EPA if already present)
            if summ and summ.get("boxScore"):
                old_box = entry.get("boxScore") or {}
                merged_box = copy.deepcopy(summ["boxScore"])
                for epa_k in ("epaOffense", "epaDefense"):
                    if epa_k in old_box and old_box[epa_k] is not None:
                        merged_box[epa_k] = old_box[epa_k]
                if not was_final_curated or entry.get("boxScore") is None:
                    entry["boxScore"] = merged_box
                else:
                    # Only backfill missing keys on already curated games
                    for bk, bv in merged_box.items():
                        if bk not in old_box or old_box[bk] is None:
                            old_box[bk] = bv
                    entry["boxScore"] = old_box

            # Win probability curve (always attach if fetched from ESPN!)
            if summ and summ.get("winProbCurve"):
                entry["winProbCurve"] = summ["winProbCurve"]

            # Headline / Summary / Top Performers: preserve if already curated for a FINAL game!
            if not was_final_curated:
                verb = "defeat" if res == "W" else ("fall to" if res == "L" else "tie")
                ot_tag = " in OT" if entry["overtime"] else ""
                default_hl = f"Bills {verb} {TEAM_META[opp_ab]['nickname']} {b_sc}–{o_sc}{ot_tag}"
                entry["headline"] = (summ.get("headline") if summ and summ.get("headline") else default_hl)
                if summ and summ.get("summary"):
                    entry["summary"] = summ["summary"]
                elif not entry.get("summary"):
                    entry["summary"] = (
                        f"Final from {entry.get('venue', 'NFL stadium')}: Buffalo {b_sc}, "
                        f"{TEAM_META[opp_ab]['name']} {o_sc} ({entry['recordAfter']})."
                    )
                if summ and summ.get("topPerformers"):
                    entry["topPerformers"] = summ["topPerformers"]
                elif not entry.get("topPerformers"):
                    entry["topPerformers"] = []
                tags = list(entry.get("tags") or [])
                if "auto-synced" not in tags:
                    tags.append("auto-synced")
                entry["tags"] = tags
        else:
            entry["status"] = "live" if live_g["state"] == "in" else "upcoming"
            entry["result"] = None
            entry["overtime"] = False
            entry["billsScore"] = live_g["homeScore"] if (is_home and live_g["state"] == "in") else (
                live_g["awayScore"] if (not is_home and live_g["state"] == "in") else None
            )
            entry["oppScore"] = live_g["awayScore"] if (is_home and live_g["state"] == "in") else (
                live_g["homeScore"] if (not is_home and live_g["state"] == "in") else None
            )
            entry["recordAfter"] = None
            entry.setdefault("headline", f"Week {wk} {'vs.' if is_home else '@'} {TEAM_META[opp_ab]['name']}")
            entry.setdefault("summary", "")
            entry.setdefault("quarters", None)
            entry.setdefault("boxScore", None)
            entry.setdefault("topPerformers", [])
            entry.setdefault("tags", [])
            if live_g.get("spread"):
                entry["spread"] = live_g["spread"]
            if live_g.get("overUnder"):
                entry["overUnder"] = live_g["overUnder"]

        new_schedule.append(entry)

    # Append any scheduled or completed 2026-27 Bills postseason games!
    po_round_order = {"WC": 19, "DIV": 20, "CONF": 21, "SB": 22}
    buf_post_games = [
        g for g in (bundle.get("postGames") or [])
        if g["away"] == "BUF" or g["home"] == "BUF"
    ]
    buf_post_games.sort(key=lambda g: po_round_order.get(g.get("playoffRound") or "", 25))
    po_w = po_l = 0
    for pg in buf_post_games:
        r_code = pg["playoffRound"] or "WC"
        v_wk = po_round_order.get(r_code, 19)
        old_g = old_by_key.get((3, v_wk))
        was_final_curated = bool(old_g and old_g.get("status") == "final")
        is_home = pg["home"] == "BUF"
        opp_ab = pg["away"] if is_home else pg["home"]
        date_et, day_et, time_et = utc_to_et_parts(pg["kickoffUtc"])
        summ = (bundle.get("billsSummaries") or {}).get(pg["espnEventId"])

        entry = copy.deepcopy(old_g) if old_g else {}
        entry["week"] = v_wk
        entry["isPlayoff"] = True
        entry["seasonType"] = 3
        entry["playoffRound"] = round_display_name(r_code, "AFC" if r_code != "SB" else None)
        entry["playoffRoundCode"] = r_code
        entry["gameId"] = pg["gameId"]
        entry["espnEventId"] = pg["espnEventId"]
        entry["kickoffUtc"] = pg["kickoffUtc"]
        entry["date"] = date_et
        entry["day"] = day_et
        entry["timeET"] = time_et
        entry["opponent"] = TEAM_META[opp_ab]["name"] if opp_ab in TEAM_META else opp_ab
        entry["opponentAbbr"] = opp_ab
        entry["location"] = "neutral" if r_code == "SB" else ("home" if is_home else "away")
        entry["venue"] = pg["venue"] or entry.get("venue") or ""
        entry["network"] = pg["network"] or entry.get("network") or "TBD"

        if pg["completed"]:
            b_sc = int(pg["homeScore"] if is_home else pg["awayScore"])
            o_sc = int(pg["awayScore"] if is_home else pg["homeScore"])
            res = "W" if b_sc > o_sc else "L"
            if res == "W":
                po_w += 1
            else:
                po_l += 1
            entry["status"] = "final"
            entry["result"] = res
            entry["overtime"] = bool(pg["overtime"])
            entry["billsScore"] = b_sc
            entry["oppScore"] = o_sc
            entry["recordAfter"] = f"{po_w}-{po_l} PO"
            if summ and summ.get("quarters"):
                entry["quarters"] = summ["quarters"]
            if summ and summ.get("boxScore"):
                entry["boxScore"] = summ["boxScore"]
            if summ and summ.get("winProbCurve"):
                entry["winProbCurve"] = summ["winProbCurve"]
            if not was_final_curated:
                verb = "defeat" if res == "W" else "fall to"
                entry["headline"] = (
                    summ["headline"] if summ and summ.get("headline")
                    else f"{entry['playoffRound']}: Bills {verb} {TEAM_META.get(opp_ab, {}).get('nickname', opp_ab)} {b_sc}–{o_sc}"
                )
                entry["summary"] = (summ.get("summary") if summ and summ.get("summary") else "")
                entry["topPerformers"] = (summ.get("topPerformers") if summ and summ.get("topPerformers") else [])
                entry["tags"] = ["playoffs", r_code.lower(), "auto-synced"]
        else:
            entry["status"] = "live" if pg["state"] == "in" else "upcoming"
            entry["result"] = None
            entry["overtime"] = False
            entry["billsScore"] = pg["homeScore"] if (is_home and pg["state"] == "in") else (
                pg["awayScore"] if (not is_home and pg["state"] == "in") else None
            )
            entry["oppScore"] = pg["awayScore"] if (is_home and pg["state"] == "in") else (
                pg["homeScore"] if (not is_home and pg["state"] == "in") else None
            )
            entry["recordAfter"] = None
            entry.setdefault("headline", f"{entry['playoffRound']}: Bills {'vs.' if is_home or r_code == 'SB' else '@'} {entry['opponent']}")
            entry.setdefault("summary", "")
            entry.setdefault("quarters", None)
            entry.setdefault("boxScore", None)
            entry.setdefault("topPerformers", [])
            entry.setdefault("tags", ["playoffs", r_code.lower()])

        new_schedule.append(entry)

    data["schedule"] = new_schedule

    # 2. Compute `latestCompletedGame` and `nextGame` dynamically
    completed_sched = [g for g in new_schedule if g.get("status") == "final"]
    upcoming_sched = [g for g in new_schedule if g.get("status") in ("upcoming", "live")]

    now_dt = parse_iso_utc(now_utc) or dt.datetime.now(dt.timezone.utc)
    latest_completed = None
    if completed_sched:
        lg = completed_sched[-1]
        lg_dt = parse_iso_utc(lg.get("kickoffUtc"))
        hrs_since = round((now_dt - lg_dt).total_seconds() / 3600.0, 1) if lg_dt else None
        latest_completed = {
            "gameId": lg.get("gameId"),
            "espnEventId": lg.get("espnEventId"),
            "seasonType": lg.get("seasonType", 2),
            "week": lg.get("week"),
            "isPlayoff": bool(lg.get("isPlayoff")),
            "playoffRound": lg.get("playoffRound"),
            "opponent": lg.get("opponent"),
            "opponentAbbr": lg.get("opponentAbbr"),
            "location": lg.get("location"),
            "date": lg.get("date"),
            "day": lg.get("day"),
            "kickoffUtc": lg.get("kickoffUtc"),
            "billsScore": lg.get("billsScore"),
            "oppScore": lg.get("oppScore"),
            "result": lg.get("result"),
            "overtime": bool(lg.get("overtime")),
            "recordAfter": lg.get("recordAfter"),
            "headline": lg.get("headline"),
            "hoursSinceKickoff": hrs_since,
        }
    data["latestCompletedGame"] = latest_completed

    next_game = None
    if upcoming_sched:
        ng = upcoming_sched[0]
        opp_ab = ng["opponentAbbr"]
        opp_t = teams.get(opp_ab)
        loc = ng.get("location", "away")
        hfa_buf = HFA_PTS if loc == "home" else (-HFA_PTS if loc == "away" else 0.0)
        win_prob = round(100.0 * logistic_win_prob(buf["rating"], opp_t["rating"], hfa_a=hfa_buf), 1) if opp_t else None
        model_spread = round((buf["rating"] - opp_t["rating"]) + hfa_buf, 1) if opp_t else None
        summ_next = (bundle.get("billsSummaries") or {}).get(ng.get("espnEventId") or "")
        spread_str = ng.get("spread")
        ou_val = ng.get("overUnder")
        if summ_next and summ_next.get("odds"):
            spread_str = summ_next["odds"].get("spread") or spread_str
            ou_val = summ_next["odds"].get("overUnder") or ou_val

        # Also check curated snapshot nextBillsGame extras
        snap = bundle.get("snapshotExtras")
        snap_next = (snap.get("nextBillsGame") if isinstance(snap, dict) else None) or {}
        if snap_next and safe_int(snap_next.get("week")) == safe_int(ng.get("week")):
            eo = snap_next.get("earlyOdds") or {}
            spread_str = spread_str or eo.get("spread")
            ou_val = ou_val or eo.get("overUnder")

        round_lbl = ng.get("playoffRound") or f"Week {ng['week']}"
        if ng.get("isPlayoff"):
            rc = str(ng.get("playoffRoundCode") or "").upper()
            po_stakes_map = {
                "WC": "Win and advance to the AFC Divisional Round.",
                "DIV": "Win and advance to the AFC Championship Game.",
                "CONF": "Win the AFC Championship and advance to Super Bowl LXI at SoFi Stadium.",
                "SB": "Super Bowl LXI — Win Buffalo's first Lombardi Trophy at SoFi Stadium.",
            }
            stakes_txt = po_stakes_map.get(rc, f"{round_lbl} elimination matchup.")
        else:
            stakes_txt = clinch_status["clinchDetail"]
        next_game = {
            "gameId": ng.get("gameId"),
            "espnEventId": ng.get("espnEventId"),
            "seasonType": ng.get("seasonType", 2),
            "week": ng.get("week"),
            "isPlayoff": bool(ng.get("isPlayoff")),
            "playoffRound": ng.get("playoffRound"),
            "playoffRoundCode": ng.get("playoffRoundCode"),
            "roundLabel": round_lbl,
            "title": f"{round_lbl} {'vs' if loc != 'away' else '@'} {TEAM_META.get(opp_ab, {}).get('name', opp_ab)}",
            "shortTitle": f"{'WK ' + str(ng['week']) if not ng.get('isPlayoff') else ng.get('playoffRoundCode', 'PO')} {'vs' if loc != 'away' else '@'} {opp_ab}",
            "opponent": ng.get("opponent"),
            "opponentAbbr": opp_ab,
            "opponentRecord": opp_t["record"] if opp_t else "",
            "isTbd": opp_t is None,
            "location": loc,
            "venue": ng.get("venue"),
            "date": ng.get("date"),
            "day": ng.get("day"),
            "timeET": ng.get("timeET"),
            "kickoffUtc": ng.get("kickoffUtc"),
            "network": ng.get("network"),
            "spread": spread_str,
            "overUnder": ou_val,
            "modelSpreadBuf": model_spread,
            "billsWinProbPct": win_prob,
            "espnPredictorBufWinPct": summ_next.get("predictorBufWinPct") if summ_next else (
                (snap_next.get("earlyOdds") or {}).get("espnMatchupPredictorBufWinPct") if snap_next else None
            ),
            "stakes": stakes_txt,
        }
    data["nextGame"] = next_game

    # 3. Update top-level `lastSyncedUtc`, `season2026`, `meta`
    data["lastSyncedUtc"] = now_utc
    current_week = compute_current_week(rem_reg, playoff_state)
    data["season2026"] = {
        "season": SEASON_YEAR,
        "postseason": f"{SEASON_YEAR}-{str(SEASON_YEAR + 1)[-2:]}",
        "seasonPhase": playoff_state["seasonPhase"],
        "currentWeek": current_week,
        "completedRegSeasonGames": len(comp_reg),
        "remainingRegSeasonGames": len(rem_reg),
        "completedPlayoffGames": len(playoff_state["completedPlayoffGames"]),
        "billsRecord": buf["record"],
        "billsWins": buf["wins"],
        "billsLosses": buf["losses"],
        "billsTies": buf["ties"],
        "billsPointsFor": buf["pf"],
        "billsPointsAgainst": buf["pa"],
        "billsPointDiff": buf["pd"],
        "billsSeed": buf["espnSeed"],
        "billsStreak": buf["streak"],
        "clinchedPlayoffs": buf["clinchedPlayoffs"],
        "clinchedDivision": buf["clinchedDiv"],
        "clinchedFirstRoundBye": clinch_status["billsSeed1Clinched"],
        "magicNumberSeed1": clinch_status["magicNumberSeed1"],
        "clinchHeadline": clinch_status["clinchHeadline"],
        "clinchDetail": clinch_status["clinchDetail"],
        "seed1ProbPct": buf_sim["seed1Pct"],
        "sbWinProbPct": buf_sim["sbWinPct"],
        "lastSyncedUtc": now_utc,
    }

    meta = data.setdefault("meta", {})
    meta["season"] = SEASON_YEAR
    meta["asOfDate"] = now_utc[:10]
    meta["asOfTimestampUTC"] = now_utc
    meta["lastSyncedUtc"] = now_utc
    meta["autoUpdated"] = True
    meta["updaterVersion"] = UPDATER_VERSION
    meta["syncSource"] = bundle["sourceType"]
    if latest_completed:
        lc_txt = (
            f"Latest Bills result: Wk {latest_completed['week']} "
            f"BUF {latest_completed['billsScore']}–{latest_completed['oppScore']} "
            f"{'vs' if latest_completed['location'] == 'home' else '@'} {latest_completed['opponentAbbr']} "
            f"({latest_completed['result']}, now {buf['record']})."
        )
    else:
        lc_txt = f"Bills {buf['record']}."
    meta["asOfContext"] = (
        f"Auto-synced {now_utc} via ESPN NFL API ({len(comp_reg)}/272 reg-season games final, "
        f"{len(rem_reg)} remaining). {lc_txt} {clinch_status['clinchHeadline']}."
    )

    # 4. Update `team` (preserving leadership, colors, storylines)
    team_obj = data.setdefault("team", {})
    rec = team_obj.setdefault("record", {})
    rec["wins"] = buf["wins"]
    rec["losses"] = buf["losses"]
    rec["ties"] = buf["ties"]
    rec["display"] = buf["record"]
    rec["winPct"] = round(buf["winPct"], 3)
    rec["home"] = buf["homeRecord"]
    rec["away"] = buf["roadRecord"]
    rec["division"] = buf["divRecord"]
    rec["conference"] = buf["confRecord"]
    rec["streak"] = buf["streak"]
    rec["gamesRemaining"] = 17 - buf["gp"]
    # Compute last 10 & interconference dynamically from completed regular-season schedule
    reg_finals = [g for g in new_schedule if not g.get("isPlayoff") and g.get("status") == "final"]
    last10 = reg_finals[-10:]
    l10_w = sum(1 for g in last10 if g.get("result") == "W")
    l10_l = sum(1 for g in last10 if g.get("result") == "L")
    l10_t = sum(1 for g in last10 if g.get("result") == "T")
    rec["lastTen"] = format_record(l10_w, l10_l, l10_t)
    nfc_g = [g for g in reg_finals if TEAM_META.get(g.get("opponentAbbr", ""), {}).get("conference") == "NFC"]
    rec["interconference"] = format_record(
        sum(1 for g in nfc_g if g.get("result") == "W"),
        sum(1 for g in nfc_g if g.get("result") == "L"),
        sum(1 for g in nfc_g if g.get("result") == "T"),
    )

    ps = team_obj.setdefault("playoffStatus", {})
    ps["currentSeed"] = buf["espnSeed"]
    ps["clinchedPlayoffs"] = buf["clinchedPlayoffs"]
    ps["clinchedDivision"] = buf["clinchedDiv"]
    ps["clinchedFirstRoundBye"] = clinch_status["billsSeed1Clinched"]
    ps["magicNumberSeed1"] = clinch_status["magicNumberSeed1"]
    ps["no1SeedProbabilityPct"] = round(buf_sim["seed1Pct"], 1)
    ps["no1SeedProbabilitySource"] = f"20,000-Trial Monte Carlo ({now_utc[:10]})"
    ps["clinchHeadline"] = clinch_status["clinchHeadline"]
    ps["no1SeedClinchPaths"] = [clinch_status["clinchDetail"]]

    ts = team_obj.setdefault("teamStats2026", {})
    gp = max(1, buf["gp"])
    ts["gamesPlayed"] = buf["gp"]
    ts["pointsFor"] = buf["pf"]
    ts["pointsForPerGame"] = round(buf["pf"] / gp, 1)
    ts["pointsAgainst"] = buf["pa"]
    ts["pointsAgainstPerGame"] = round(buf["pa"] / gp, 1)
    ts["pointDifferential"] = buf["pd"]
    ts["marginOfVictory"] = round(buf["pd"] / gp, 1)
    ts["srs"] = buf["srs"]

    # Enrich teamStats2026 from live ESPN team statistics or curated snapshot
    bts = bundle.get("bufTeamStats")
    if bts and isinstance(bts.get("results"), dict):
        cats = {
            c.get("name"): {s.get("name"): safe_float(s.get("value")) for s in (c.get("stats") or [])}
            for c in ((bts["results"].get("stats") or {}).get("categories") or [])
        }
        pas_c = cats.get("passing") or {}
        rsh_c = cats.get("rushing") or {}
        msc_c = cats.get("miscellaneous") or {}
        dfn_c = cats.get("defensive") or {}
        scr_c = cats.get("scoring") or {}
        if pas_c.get("netPassingYards", 0) > 0:
            ts["netPassingYards"] = int(round(pas_c["netPassingYards"]))
        if pas_c.get("passingYards", 0) > 0:
            ts["grossPassingYards"] = int(round(pas_c["passingYards"]))
        if pas_c.get("passingTouchdowns", 0) > 0:
            ts["passingTDs"] = int(round(pas_c["passingTouchdowns"]))
        if rsh_c.get("rushingYards", 0) > 0:
            ts["rushingYards"] = int(round(rsh_c["rushingYards"]))
            ts["rushingYardsPerGame"] = round(rsh_c["rushingYards"] / gp, 1)
            ts["rushingYardsPerAtt"] = round(rsh_c.get("yardsPerRushAttempt", ts.get("rushingYardsPerAtt", 0.0)), 1)
        if rsh_c.get("rushingTouchdowns", 0) > 0:
            ts["rushingTDs"] = int(round(rsh_c["rushingTouchdowns"]))
        if ts.get("netPassingYards") and ts.get("rushingYards"):
            ts["totalOffensiveYards"] = int(ts["netPassingYards"]) + int(ts["rushingYards"])
            ts["yardsPerGame"] = round(ts["totalOffensiveYards"] / gp, 1)
        if scr_c.get("totalTouchdowns", 0) > 0:
            ts["totalTDs"] = int(round(scr_c["totalTouchdowns"]))
        if dfn_c.get("sacks", 0) > 0:
            ts["sacksByDefense"] = int(round(dfn_c["sacks"]))
        if msc_c.get("thirdDownConvPct", 0) > 0:
            ts["thirdDownPct"] = round(msc_c["thirdDownConvPct"], 1)
            if msc_c.get("thirdDownConvs") and msc_c.get("thirdDownAttempts"):
                ts["thirdDownConv"] = f"{int(round(msc_c['thirdDownConvs']))}/{int(round(msc_c['thirdDownAttempts']))}"
    elif isinstance(bundle.get("snapshotExtras"), dict):
        tt = (bundle["snapshotExtras"].get("updatedStarStats") or {}).get("teamTotals") or {}
        if tt.get("totalYards"):
            ts["totalOffensiveYards"] = safe_int(tt["totalYards"])
            ts["yardsPerGame"] = safe_float(tt.get("yardsPerGame"), round(ts["totalOffensiveYards"] / gp, 1))
        if tt.get("rushingYards"):
            ts["rushingYards"] = safe_int(tt["rushingYards"])
            ts["rushingYardsPerGame"] = safe_float(tt.get("rushingYardsPerGame"), round(ts["rushingYards"] / gp, 1))
        if tt.get("passingYards"):
            ts["grossPassingYards"] = safe_int(tt["passingYards"])
        if tt.get("defensiveSacks"):
            ts["sacksByDefense"] = safe_int(tt["defensiveSacks"])
        if tt.get("thirdDownPct"):
            ts["thirdDownPct"] = safe_float(tt["thirdDownPct"])
        if tt.get("turnoverDiff") is not None:
            ts["turnoverDifferential"] = safe_int(tt["turnoverDiff"])

    hc = (team_obj.get("leadership") or {}).get("headCoach")
    if isinstance(hc, dict):
        hc["record"] = buf["record"]

    # 5. Update `stadium.homeRecord2026`
    if isinstance(data.get("stadium"), dict):
        data["stadium"]["homeRecord2026"] = buf["homeRecord"]

    # 6. Update `rosterAndStats`
    if isinstance(data.get("rosterAndStats"), dict):
        _apply_live_athlete_stats(data["rosterAndStats"], bundle, buf["gp"])

    # 7. Rebuild live `standings` (preserving existing per-team `qb` / `note` where helpful)
    old_standings = data.get("standings") or {}
    old_team_notes: Dict[str, Dict[str, Any]] = {}
    for ckey in ("afc", "nfc"):
        pp_c = (old_standings.get("playoffPicture") or {}).get(ckey) or {}
        for lst_k in ("seeds", "bubble", "eliminated"):
            for item in pp_c.get(lst_k) or []:
                ab = norm_abbr(item.get("abbr"))
                if ab in TEAM_META:
                    old_team_notes[ab] = item

    # AFC East table
    afc_east_teams = [t for t in teams.values() if t["division"] == "AFC East"]
    afc_east_teams.sort(key=lambda t: (t["espnSeed"], -t["winPct"]))
    afc_east_out: List[Dict[str, Any]] = []
    for rk, t in enumerate(afc_east_teams, start=1):
        ab = t["abbr"]
        sim_t = baseline["teams"][ab]
        if t["clinchedBye"]:
            st_lbl = "Clinched AFC #1 Seed & Bye"
            cl_code = "xyz"
        elif t["clinchedDiv"]:
            st_lbl = f"Clinched AFC East ({clinch_status['clinchHeadline']})" if ab == "BUF" else "Clinched AFC East"
            cl_code = "xy"
        elif t["eliminated"]:
            st_lbl = "Mathematically Eliminated"
            cl_code = "e"
        else:
            st_lbl = f"AFC #{t['espnSeed']} ({sim_t['makePlayoffsPct']:.1f}% playoffs)"
            cl_code = "x" if t["clinchedPlayoffs"] else ""
        afc_east_out.append({
            "rank": rk,
            "team": t["name"],
            "abbr": ab,
            "wins": t["wins"],
            "losses": t["losses"],
            "ties": t["ties"],
            "record": t["record"],
            "pct": round(t["winPct"], 3),
            "pf": t["pf"],
            "pa": t["pa"],
            "diff": f"{t['pd']:+d}",
            "status": st_lbl,
            "clinched": cl_code,
        })

    def _build_conf_picture(conf_name: str) -> Dict[str, Any]:
        c_teams = [t for t in teams.values() if t["conference"] == conf_name]
        c_teams.sort(key=lambda t: t["espnSeed"])
        seeds_out: List[Dict[str, Any]] = []
        bubble_out: List[Dict[str, Any]] = []
        elim_out: List[Dict[str, Any]] = []

        for t in c_teams:
            ab = t["abbr"]
            meta_t = TEAM_META[ab]
            sim_t = baseline["teams"][ab]
            old_t = old_team_notes.get(ab, {})
            seed = t["espnSeed"]
            sim_rating_100 = int(round(max(60, min(99, 80 + 1.5 * t["rating"]))))

            if seed <= 7:
                if seed == 1:
                    tier = "Division Leader (First-Round Bye)"
                elif seed <= 4:
                    tier = "Division Leader"
                else:
                    tier = f"Wild Card {seed - 4}"

                if t["clinchedBye"]:
                    clinched_txt = f"{conf_name} #1 Seed & Bye"
                elif t["clinchedDiv"]:
                    clinched_txt = t["division"]
                elif t["clinchedPlayoffs"]:
                    clinched_txt = "Playoffs"
                else:
                    clinched_txt = None

                po_pct = sim_t["makePlayoffsPct"]
                po_prob_str = "100%" if po_pct >= 99.95 else (">99%" if po_pct >= 99.0 else f"{round(po_pct)}%")
                note = (
                    clinch_status["clinchDetail"]
                    if ab == "BUF"
                    else f"{t['record']} ({t['pd']:+d} PD, {t['confRecord']} {conf_name}, streak {t['streak']}). "
                         f"Sim: {sim_t['makePlayoffsPct']:.1f}% playoffs, {sim_t['sbWinPct']:.1f}% SB LXI."
                )
                seeds_out.append({
                    "seed": seed,
                    "team": t["name"],
                    "city": meta_t["city"],
                    "nickname": meta_t["nickname"],
                    "abbr": ab,
                    "division": t["division"],
                    "wins": t["wins"],
                    "losses": t["losses"],
                    "ties": t["ties"],
                    "record": t["record"],
                    "pf": t["pf"],
                    "pa": t["pa"],
                    "pd": t["pd"],
                    "tier": tier,
                    "clinched": clinched_txt,
                    "playoffProb": po_prob_str,
                    "simPlayoffPct": sim_t["makePlayoffsPct"],
                    "qb": old_t.get("qb") or meta_t["qb"],
                    "primaryColor": meta_t["primaryColor"],
                    "secondaryColor": meta_t["secondaryColor"],
                    "note": note,
                    "simRating": sim_rating_100,
                    "simRatingEstimated": True,
                })
            elif not t["eliminated"]:
                bubble_out.append({
                    "rank": seed,
                    "abbr": ab,
                    "team": t["name"],
                    "division": t["division"],
                    "record": t["record"],
                    "divRecord": t["divRecord"],
                    "confRecord": t["confRecord"],
                    "pf": t["pf"],
                    "pa": t["pa"],
                    "pd": t["pd"],
                    "nextGenPlayoffPct": f"{round(sim_t['makePlayoffsPct'])}%",
                    "simPlayoffPct": sim_t["makePlayoffsPct"],
                    "note": f"{t['record']} ({t['pd']:+d} PD, {t['confRecord']} {conf_name}); {sim_t['makePlayoffsPct']:.1f}% sim playoff odds.",
                })
            else:
                elim_out.append({
                    "rank": seed,
                    "abbr": ab,
                    "team": t["name"],
                    "record": t["record"],
                    "pf": t["pf"],
                    "pa": t["pa"],
                    "pd": t["pd"],
                })
        return {"seeds": seeds_out, "bubble": bubble_out, "eliminated": elim_out}

    data["standings"] = {
        "asOfNote": (
            f"Live standings auto-synced {now_utc} ({len(comp_reg)}/272 reg-season games final; "
            f"{len(rem_reg)} remaining). Bills {buf['record']} (#{buf['espnSeed']} AFC)."
        ),
        "afcEast": afc_east_out,
        "playoffPicture": {
            "afc": _build_conf_picture("AFC"),
            "nfc": _build_conf_picture("NFC"),
        },
        "playoffSchedule": old_standings.get("playoffSchedule") or [],
    }

    # 8. Update `superBowlLXI` live matchup/result if scheduled/final
    sb_games = [g for g in (bundle.get("postGames") or []) if g.get("playoffRound") == "SB"]
    if sb_games and isinstance(data.get("superBowlLXI"), dict):
        sbg = sb_games[0]
        if is_canonical_team(sbg["away"]) and is_canonical_team(sbg["home"]):
            data["superBowlLXI"]["matchup"] = f"{TEAM_META[sbg['away']]['name']} vs. {TEAM_META[sbg['home']]['name']}"
            data["superBowlLXI"]["away"] = sbg["away"]
            data["superBowlLXI"]["home"] = sbg["home"]
            if sbg["completed"]:
                data["superBowlLXI"]["finalScore"] = f"{sbg['away']} {sbg['awayScore']}, {sbg['home']} {sbg['homeScore']}"
                data["superBowlLXI"]["champion"] = sbg["winner"]

    # 9. Update `rushingRace` (live NFL Rushing Title tracker — James Cook III vs Jahmyr Gibbs & field)
    rl_raw = bundle.get("rushingLeaders")
    if isinstance(rl_raw, list) and len(rl_raw) >= 2:
        prev_rr = data.get("rushingRace") if isinstance(data.get("rushingRace"), dict) else {}
        prev_notes = {
            (r.get("name"), r.get("abbr")): r.get("note")
            for r in (prev_rr.get("top4") or [])
            if isinstance(r, dict) and r.get("note")
        }
        top4_out: List[Dict[str, Any]] = []
        for row in rl_raw[:4]:
            ab = row.get("abbr") or ""
            tm_obj = teams.get(ab)
            tm_rem = max(0, 17 - tm_obj["gp"]) if tm_obj else max(0, 17 - safe_int(row.get("gamesPlayed")))
            rec_row: Dict[str, Any] = {
                "rank": safe_int(row.get("rank"), len(top4_out) + 1),
                "name": str(row.get("name") or ""),
                "abbr": ab,
                "yards": safe_int(row.get("yards")),
                "att": safe_int(row.get("att")),
                "avg": round(safe_float(row.get("avg")), 1),
                "tds": safe_int(row.get("tds")),
                "gamesPlayed": safe_int(row.get("gamesPlayed")),
                "gamesRemaining": tm_rem,
            }
            prior_note = prev_notes.get((rec_row["name"], ab))
            if prior_note and len(rem_reg) > 0:
                rec_row["note"] = prior_note
            top4_out.append(rec_row)
        data["rushingRace"] = {
            "updatedUtc": now_utc,
            "seasonComplete": len(rem_reg) == 0,
            "top4": top4_out,
        }

    return data


def build_sim_verified(
    teams: Dict[str, Dict[str, Any]],
    rem_reg_games: List[Dict[str, Any]],
    playoff_state: Dict[str, Any],
    baseline: Dict[str, Any],
    leverage: List[Dict[str, Any]],
    calibration: Dict[str, Any],
    sensitivity: List[Dict[str, Any]],
    clinch_status: Dict[str, Any],
    next_game: Optional[Dict[str, Any]],
    n_trials: int,
    base_seed: int,
    elapsed_sec: float,
    now_utc: str,
    source_label: str,
    completed_reg_count: int,
) -> Dict[str, Any]:
    """Assemble `window.__BILLS_SIM_VERIFIED__` (backward-compatible + dynamic playoff/clinch fields)."""
    all_t = baseline["teams"]
    afc_ranked = sorted(
        [t for t in all_t.values() if t["conference"] == "AFC"],
        key=lambda x: (x["seed1Pct"], x["sbWinPct"], x["makePlayoffsPct"], x["rating"]),
        reverse=True,
    )
    nfc_ranked = sorted(
        [t for t in all_t.values() if t["conference"] == "NFC"],
        key=lambda x: (x["seed1Pct"], x["sbWinPct"], x["makePlayoffsPct"], x["rating"]),
        reverse=True,
    )

    afc_contenders = afc_ranked[:8]
    nfc_contenders = nfc_ranked[:10]
    contenders = sorted(
        afc_contenders + nfc_contenders,
        key=lambda x: (x["sbWinPct"], x["sbAppearPct"], x["rating"]),
        reverse=True,
    )

    # Projected bracket (most probable assignment of seeds 1..7, or exact locked seeds in playoffs)
    def _projected_seeds(conf: str) -> List[Dict[str, Any]]:
        if playoff_state["regularSeasonComplete"] and playoff_state["lockedSeeds"][conf]:
            return [
                {
                    "seed": idx,
                    "abbr": ab,
                    "name": teams[ab]["name"],
                    "record": teams[ab]["record"],
                    "seedProbPct": 100.0,
                    "sbWinPct": all_t[ab]["sbWinPct"],
                    "locked": True,
                }
                for idx, ab in enumerate(playoff_state["lockedSeeds"][conf], start=1)
            ]
        c_list = [t for t in all_t.values() if t["conference"] == conf]
        used = set()
        out = []
        for s in range(1, 8):
            best = None
            best_v = -1.0
            for t in c_list:
                if t["abbr"] in used:
                    continue
                v = t["seedDistPct"][str(s)]
                if v > best_v:
                    best_v = v
                    best = t
            if best:
                used.add(best["abbr"])
                out.append({
                    "seed": s,
                    "abbr": best["abbr"],
                    "name": best["name"],
                    "record": best["currentRecord"],
                    "seedProbPct": best_v,
                    "sbWinPct": best["sbWinPct"],
                    "locked": False,
                })
        return out

    # Remaining Bills games list with model win probabilities
    rem_bills: List[Dict[str, Any]] = []
    for g in rem_reg_games:
        if g["away"] == "BUF" or g["home"] == "BUF":
            is_h = g["home"] == "BUF"
            opp = g["away"] if is_h else g["home"]
            hfa = HFA_PTS if is_h else -HFA_PTS
            wp = round(100.0 * logistic_win_prob(teams["BUF"]["rating"], teams[opp]["rating"], hfa_a=hfa), 1)
            sp = round((teams["BUF"]["rating"] - teams[opp]["rating"]) + hfa, 1)
            rem_bills.append({
                "gameId": g["gameId"],
                "week": g["week"],
                "opponent": opp,
                "location": "home" if is_h else "away",
                "kickoffUtc": g["kickoffUtc"],
                "network": g["network"],
                "modelSpreadBuf": sp,
                "billsWinProbPct": wp,
            })

    pivotal_ids = {r["gameId"] for r in leverage}
    rem_sched_out = []
    for g in rem_reg_games:
        p_h = logistic_win_prob(teams[g["home"]]["rating"], teams[g["away"]]["rating"], hfa_a=HFA_PTS)
        rem_sched_out.append({
            "gameId": g["gameId"],
            "week": g["week"],
            "seasonType": 2,
            "away": g["away"],
            "home": g["home"],
            "label": g["label"],
            "kickoffUtc": g["kickoffUtc"],
            "network": g["network"],
            "pivotal": g["gameId"] in pivotal_ids,
            "isBillsGame": g["away"] == "BUF" or g["home"] == "BUF",
            "awayWinProbPct": round(100.0 * (1.0 - p_h), 1),
            "homeWinProbPct": round(100.0 * p_h, 1),
        })
    for pg in playoff_state.get("scheduledPlayoffGames") or []:
        hfa = 0.0 if (pg.get("neutralSite") or pg.get("round") == "SB") else HFA_PTS
        p_h = logistic_win_prob(teams[pg["home"]]["rating"], teams[pg["away"]]["rating"], hfa_a=hfa)
        rem_sched_out.append({
            "gameId": pg["gameId"],
            "week": PO_ROUND_WEEK.get(str(pg.get("round") or "").upper(), 19),
            "seasonType": 3,
            "playoffRound": pg["round"],
            "away": pg["away"],
            "home": pg["home"],
            "label": pg["label"],
            "kickoffUtc": pg["kickoffUtc"],
            "network": pg["network"],
            "pivotal": True,
            "isBillsGame": pg["away"] == "BUF" or pg["home"] == "BUF",
            "awayWinProbPct": round(100.0 * (1.0 - p_h), 1),
            "homeWinProbPct": round(100.0 * p_h, 1),
        })

    current_week = compute_current_week(rem_reg_games, playoff_state)

    bills_summary = {
        **all_t["BUF"],
        "pathBreakdown": baseline["billsPathBreakdown"],
        "clinchStatus": clinch_status,
        "nextGameModelSpreadBuf": next_game["modelSpreadBuf"] if next_game else None,
        "nextGameWinProbPct": next_game["billsWinProbPct"] if next_game else None,
        "remainingBillsGames": rem_bills,
    }
    # Preserve handy week-specific keys if still unplayed
    for rb in rem_bills:
        if rb["week"] == 17 and rb["opponent"] == "MIA":
            bills_summary["wk17AtMiaWinProbPct"] = rb["billsWinProbPct"]
        elif rb["week"] == 18 and rb["opponent"] == "NYJ":
            bills_summary["wk18VsNyjWinProbPct"] = rb["billsWinProbPct"]

    return {
        "meta": {
            "generatedAtUTC": now_utc,
            "dataSnapshot": (
                f"Auto-synced {now_utc} ({source_label}). "
                f"{completed_reg_count}/272 reg-season games final; "
                f"{len(rem_reg_games)} reg-season & {len(playoff_state['scheduledPlayoffGames'])} scheduled playoff games remaining."
            ),
            "seasonPhase": playoff_state["seasonPhase"],
            "currentWeek": current_week,
            "baselineTrials": n_trials,
            "leverageTrialsPerBranch": LEVERAGE_TRIALS,
            "prngSeed": base_seed,
            "completedRegularSeasonGames": completed_reg_count,
            "remainingGamesCount": len(rem_reg_games),
            "remainingPlayoffGamesCount": len(playoff_state["scheduledPlayoffGames"]),
            "pythonRuntimeSec": round(elapsed_sec, 2),
            "source": source_label,
            "updaterVersion": UPDATER_VERSION,
        },
        "methodology": {
            "ratingScale": "Neutral-field spread points above NFL average (0.0 = league average; 1.0 pt == 25 Elo pts; Elo = 1500 + 25 * Rating).",
            "ratingFormula": "R_i = zero_center(0.45 * (0.90 * SRS_i) + 0.30 * (PythSpread_i + 0.5*SoS_i) + 0.25 * (SmoothedRecSpread_i + 0.5*SoS_i))",
            "parameters": {
                "hfaPts": HFA_PTS,
                "hfaElo": round(HFA_PTS * ELO_PER_PT, 1),
                "superBowlHfaPts": 0.0,
                "eloPerPoint": ELO_PER_PT,
                "logisticScalePts": round(LOGISTIC_SCALE_PTS, 4),
                "pythagoreanExponent": PYTH_EXP,
                "recordLaplacePriorGames": RECORD_PRIOR_GAMES,
                "srsShrinkage": SRS_SHRINKAGE,
                "weights": {"srs": W_SRS, "pythagorean": W_PYTH, "record": W_REC},
            },
            "winProbabilityFormula": "P(A beats B) = 1 / (1 + exp(-((R_A - R_B + HFA) / 6.9487))) == 1 / (1 + 10^(-(Elo_A - Elo_B + HFA_Elo) / 400))",
            "regularSeasonScope": (
                f"All {len(rem_reg_games)} remaining 2026 regular-season games with verified 17-game invariants across all 32 teams."
                if rem_reg_games else "2026 regular season complete (272/272 final); live 14-team NFL Playoffs active."
            ),
            "playoffRules": "Full 14-team NFL bracket with #1 seed First-Round Bye, authentic Divisional Round re-seeding (#1 hosts lowest remaining Wild Card winner), higher seed hosts Conference Championship, neutral-site Super Bowl LXI at SoFi Stadium. Completed playoff winners lock automatically.",
            "tiebreakerHierarchy": "Win% -> Division Winner First (respecting clinched divisions & #1 bye locks) -> Head-to-Head (all completed 2026 games + simulated games) -> Division W% (intra-div) -> Conference W% -> Power Rating proxy for SOV/SOS.",
            "monteCarloStandardError": {
                "at50Pct": round(100.0 * math.sqrt(0.25 / n_trials), 3),
                "at20Pct": round(100.0 * math.sqrt(0.16 / n_trials), 3),
                "note": f"95% CI half-width at {n_trials:,} trials is <= +/-{1.96 * 100.0 * math.sqrt(0.25 / n_trials):.2f}% at p=50%.",
            },
        },
        "billsSummary": bills_summary,
        "contenders": contenders,
        "afcPlayoffOdds": afc_contenders,
        "nfcPlayoffOdds": nfc_contenders,
        "allTeams": all_t,
        "leverageTable": leverage,
        "leverageGames": leverage[:5],
        "projectedBracket": {
            "seasonPhase": playoff_state["seasonPhase"],
            "afc": _projected_seeds("AFC"),
            "nfc": _projected_seeds("NFC"),
            "lockedSeeds": playoff_state["lockedSeeds"],
            "completedPlayoffGames": playoff_state["completedPlayoffGames"],
            "scheduledPlayoffGames": playoff_state["scheduledPlayoffGames"],
            "superBowlWinner": playoff_state["superBowlWinner"],
        },
        "calibration": calibration,
        "sensitivityGrid": sensitivity,
        "remainingSchedule": rem_sched_out,
    }


def build_sim_engine_state(
    teams: Dict[str, Dict[str, Any]],
    h2h_pairs: List[Tuple[str, str]],
    rem_reg_games: List[Dict[str, Any]],
    playoff_state: Dict[str, Any],
    leverage: List[Dict[str, Any]],
    sim_verified: Dict[str, Any],
    base_seed: int,
    now_utc: str,
) -> Dict[str, Any]:
    """
    Build compact JSON state block injected into `AUTO_UPDATE:SIM_ENGINE_STATE_START/END`
    for direct consumption by in-browser `window.BillsSimEngine` (<15ms 2,500-trial live sim).
    """
    pivotal_ids = {r["gameId"] for r in leverage}

    # Exact canonical division-grouped 32-team array matching BillsSimEngine TypedArray layout
    # [abbr, name, confIdx, divIdx, w, l, t, pf, pa, sos, clinchedDiv, cw, cl, ct, dw, dl, dt, clinchedBye, espnSeed, rating]
    raw_teams = []
    for ab in ID_TO_ABBR:
        t = teams[ab]
        raw_teams.append([
            ab,
            t["name"],
            t["confIdx"],
            t["divIdx"],
            t["wins"],
            t["losses"],
            t["ties"],
            t["pf"],
            t["pa"],
            t["sos"],
            1 if t["clinchedDiv"] else 0,
            t["confW"],
            t["confL"],
            t["confT"],
            t["divW"],
            t["divL"],
            t["divT"],
            1 if t["clinchedBye"] else 0,
            t["espnSeed"],
            round(t["rating"], 3),
        ])

    # Compress H2H pairs into net-nonzero [winner, loser, count] or flat pairs (keep exact [w, l] pairs for backward simplicity!)
    # Net compression keeps array compact (~180 pairs max) while preserving exact net H2H counts.
    net_h2h: Dict[Tuple[str, str], int] = defaultdict(int)
    for w_ab, l_ab in h2h_pairs:
        if w_ab < l_ab:
            net_h2h[(w_ab, l_ab)] += 1
        else:
            net_h2h[(l_ab, w_ab)] -= 1
    compact_h2h_pairs: List[List[str]] = []
    for (a, b), net in sorted(net_h2h.items()):
        if net > 0:
            for _ in range(net):
                compact_h2h_pairs.append([a, b])
        elif net < 0:
            for _ in range(-net):
                compact_h2h_pairs.append([b, a])

    # Remaining games: [gameId, week, away, home, label, isPivotal(0|1), seasonType(2|3), playoffRound("")]
    raw_games: List[List[Any]] = []
    for g in rem_reg_games:
        raw_games.append([
            g["gameId"],
            g["week"],
            g["away"],
            g["home"],
            g["label"],
            1 if g["gameId"] in pivotal_ids else 0,
            2,
            "",
        ])

    afc_cont = [t["abbr"] for t in sim_verified["afcPlayoffOdds"]]
    nfc_cont = [t["abbr"] for t in sim_verified["nfcPlayoffOdds"]]

    return {
        "version": f"{UPDATER_VERSION}-auto",
        "dataSnapshot": now_utc,
        "prngSeed": base_seed,
        "seasonPhase": playoff_state["seasonPhase"],
        "rawTeams": raw_teams,
        "preexistingH2H": compact_h2h_pairs,
        "rawGames": raw_games,
        "playoffState": {
            "regularSeasonComplete": playoff_state["regularSeasonComplete"],
            "lockedSeeds": playoff_state["lockedSeeds"],
            "completedPlayoffGames": [
                {
                    "gameId": pg["gameId"],
                    "round": pg["round"],
                    "conference": pg["conference"],
                    "away": pg["away"],
                    "home": pg["home"],
                    "winner": pg["winner"],
                    "awayScore": pg["awayScore"],
                    "homeScore": pg["homeScore"],
                }
                for pg in playoff_state["completedPlayoffGames"]
            ],
            "scheduledPlayoffGames": [
                {
                    "gameId": pg["gameId"],
                    "round": pg["round"],
                    "conference": pg["conference"],
                    "away": pg["away"],
                    "home": pg["home"],
                    "label": pg["label"],
                    "kickoffUtc": pg.get("kickoffUtc"),
                    "network": pg.get("network"),
                    "neutralSite": bool(pg.get("neutralSite") or pg["round"] == "SB"),
                }
                for pg in playoff_state["scheduledPlayoffGames"]
            ],
            "superBowlWinner": playoff_state["superBowlWinner"],
        },
        "afcContenders": afc_cont,
        "nfcContenders": nfc_cont,
        "pivotalGameIds": [r["gameId"] for r in leverage],
    }


# ---------------------------------------------------------------------------
# 6. Sentinel Extraction, Injection, Canonical Diffing & Safety Validator
# ---------------------------------------------------------------------------
VOLATILE_KEYS = {
    "generatedAtUTC",
    "pythonRuntimeSec",
    "lastSyncedUtc",
    "updatedUtc",
    "asOfTimestampUTC",
    "asOfDate",
    "asOfContext",
    "asOfNote",
    "dataSnapshot",
    "hoursSinceKickoff",
    "no1SeedProbabilitySource",
    "source",
    "syncSource",
}


def strip_volatile(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: strip_volatile(v) for k, v in obj.items() if k not in VOLATILE_KEYS}
    if isinstance(obj, list):
        return [strip_volatile(x) for x in obj]
    return obj


def extract_sentinel_block(html: str, start_marker: str, end_marker: str) -> Tuple[int, int, str]:
    s_count = html.count(start_marker)
    e_count = html.count(end_marker)
    if s_count != 1 or e_count != 1:
        raise UpdaterError(
            f"Sentinel marker integrity failure: found {s_count}x '{start_marker}' and {e_count}x '{end_marker}' (expected 1 each)."
        )
    s_idx = html.index(start_marker)
    e_idx = html.index(end_marker)
    if e_idx <= s_idx:
        raise UpdaterError(f"Sentinel markers out of order: '{end_marker}' appears before '{start_marker}'.")
    inner_start = s_idx + len(start_marker)
    return (inner_start, e_idx, html[inner_start:e_idx])


def parse_assignment_json(block_text: str, global_name: str) -> Any:
    pattern = re.compile(rf"^\s*{re.escape(global_name)}\s*=\s*(.*?)\s*;?\s*$", re.DOTALL)
    m = pattern.match(block_text.strip())
    if not m:
        raise UpdaterError(f"Could not find `{global_name} = <JSON>;` inside sentinel block.")
    raw_json = m.group(1).replace("<\\/", "</")
    try:
        return json.loads(raw_json)
    except json.JSONDecodeError as exc:
        raise UpdaterError(f"Invalid JSON in `{global_name}` sentinel block: {exc}") from exc


def extract_existing_data_fallback(html: str) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """
    Read existing `__BILLS_DATA__`, `__BILLS_SIM_VERIFIED__`, and `__BILLS_SIM_ENGINE_STATE__`
    from sentinel blocks if present, falling back to plain line regex for pre-v8 dry-runs.
    """
    existing: Dict[str, Any] = {"data": None, "sim": None, "engine": None}
    for key, (sm, em, gname) in MARKERS.items():
        if sm in html and em in html:
            _, _, inner = extract_sentinel_block(html, sm, em)
            existing[key] = parse_assignment_json(inner, gname)
        else:
            # Fallback for inspecting pre-sentinel v7 index.html in --dry-run
            pat = re.compile(rf"^{re.escape(gname)}\s*=\s*(\{{.*\}});?\s*$", re.MULTILINE)
            m = pat.search(html)
            if m:
                try:
                    existing[key] = json.loads(m.group(1).replace("<\\/", "</"))
                except json.JSONDecodeError:
                    existing[key] = None
    return (existing["data"], existing["sim"], existing["engine"])


def inject_all_sentinels(
    html: str,
    bills_data: Dict[str, Any],
    sim_verified: Dict[str, Any],
    engine_state: Dict[str, Any],
) -> str:
    payloads = {
        "data": bills_data,
        "sim": sim_verified,
        "engine": engine_state,
    }
    updated = html
    for key, (sm, em, gname) in MARKERS.items():
        inner_start, end_idx, _ = extract_sentinel_block(updated, sm, em)
        replacement = f"\n{gname} = {js_safe_json(payloads[key])};\n"
        updated = updated[:inner_start] + replacement + updated[end_idx:]
    return updated


def has_meaningful_diff(
    old_data: Optional[Dict[str, Any]],
    old_sim: Optional[Dict[str, Any]],
    old_engine: Optional[Dict[str, Any]],
    new_data: Dict[str, Any],
    new_sim: Dict[str, Any],
    new_engine: Dict[str, Any],
) -> Tuple[bool, List[str]]:
    """Canonical diff check ignoring timestamps/runtimes so no-op runs skip writes cleanly."""
    reasons: List[str] = []
    if old_data is None or old_sim is None or old_engine is None:
        return (True, ["initial_sentinel_population"])

    if strip_volatile(old_engine) != strip_volatile(new_engine):
        reasons.append("engine_state_changed")
    if strip_volatile(old_data) != strip_volatile(new_data):
        reasons.append("bills_data_changed")

    # Compare sim_verified excluding volatile metadata; check probability/team deltas
    old_s_clean = strip_volatile(old_sim)
    new_s_clean = strip_volatile(new_sim)
    if old_s_clean != new_s_clean:
        # Check if bills headline probabilities moved >= 0.05% or structure changed
        old_b = (old_sim.get("billsSummary") or {})
        new_b = (new_sim.get("billsSummary") or {})
        prob_delta = max(
            abs(safe_float(old_b.get(k)) - safe_float(new_b.get(k)))
            for k in ("seed1Pct", "confChampPct", "sbAppearPct", "sbWinPct")
        )
        if prob_delta >= 0.05 or reasons:
            reasons.append(f"sim_verified_changed(max_bills_delta={prob_delta:.2f}%)")
        else:
            # Check any other field delta
            reasons.append("sim_verified_metadata_or_team_changed")

    return (len(reasons) > 0, reasons)


def validate_candidate_html(
    html: str,
    require_sentinels: bool = True,
    run_node_checks: bool = True,
) -> Dict[str, Any]:
    """
    Comprehensive safety validator executed BEFORE writing `index.html` (and by `--verify-only`).
    Checks sentinel integrity, JSON parsing, 32-team invariants, probability bounds,
    zero local-path leaks, zero unescaped `</script>` inside JSON, and `node --check`.
    """
    report: Dict[str, Any] = {
        "sentinelsOk": False,
        "teamsCount": 0,
        "totalSbWinPct": 0.0,
        "afcSeed1PctSum": 0.0,
        "nfcSeed1PctSum": 0.0,
        "scriptsChecked": 0,
        "nodeSyntaxOk": None,
        "nodeEngineSmokeOk": None,
        "leaksFound": [],
    }

    parsed: Dict[str, Any] = {}
    for key, (sm, em, gname) in MARKERS.items():
        if not require_sentinels and (sm not in html or em not in html):
            continue
        _, _, inner = extract_sentinel_block(html, sm, em)
        if "</script" in inner.lower():
            raise UpdaterError(f"Unescaped </script> detected inside `{gname}` sentinel block!")
        # Strict JSON parse (rejects NaN / Infinity via parse_constant!)
        def _reject_nonfinite(tok: str) -> None:
            raise UpdaterError(f"Non-finite JSON token `{tok}` in `{gname}`!")

        pattern = re.compile(rf"^\s*{re.escape(gname)}\s*=\s*(.*?)\s*;?\s*$", re.DOTALL)
        m = pattern.match(inner.strip())
        if not m:
            raise UpdaterError(f"Malformed assignment in `{gname}` sentinel block.")
        raw_j = m.group(1).replace("<\\/", "</")
        obj = json.loads(raw_j, parse_constant=_reject_nonfinite)
        parsed[key] = obj

    if require_sentinels:
        assert len(parsed) == 3
        report["sentinelsOk"] = True

        # Check BILLS_DATA
        bdata = parsed["data"]
        for req_k in ("meta", "team", "schedule", "standings", "season2026", "lastSyncedUtc"):
            if req_k not in bdata:
                raise UpdaterError(f"Missing required key `{req_k}` in __BILLS_DATA__")
        afc_seeds = ((bdata["standings"].get("playoffPicture") or {}).get("afc") or {}).get("seeds") or []
        nfc_seeds = ((bdata["standings"].get("playoffPicture") or {}).get("nfc") or {}).get("seeds") or []
        if len(afc_seeds) != 7 or len(nfc_seeds) != 7:
            raise UpdaterError(f"Standings playoffPicture must have 7 AFC and 7 NFC seeds (got {len(afc_seeds)}/{len(nfc_seeds)})")

        # Check SIM_VERIFIED
        sim = parsed["sim"]
        all_teams = sim.get("allTeams") or {}
        if len(all_teams) != 32:
            raise UpdaterError(f"__BILLS_SIM_VERIFIED__.allTeams must have 32 teams, got {len(all_teams)}")
        if "WSH" in all_teams:
            raise UpdaterError("Unnormalized team code 'WSH' leaked into __BILLS_SIM_VERIFIED__!")
        for ab in TEAM_META:
            if ab not in all_teams:
                raise UpdaterError(f"Missing canonical team `{ab}` in __BILLS_SIM_VERIFIED__.allTeams")
            t = all_teams[ab]
            for pk in ("makePlayoffsPct", "seed1Pct", "divRoundPct", "confChampPct", "sbAppearPct", "sbWinPct"):
                val = t.get(pk)
                if not isinstance(val, (int, float)) or math.isnan(val) or val < 0.0 or val > 100.0:
                    raise UpdaterError(f"Invalid probability {ab}.{pk} = {val}")
            # Monotonic playoff advancement check (within rounding tolerance 0.1%)
            if not (
                t["makePlayoffsPct"] + 0.1 >= t["divRoundPct"]
                and t["divRoundPct"] + 0.1 >= t["confChampPct"]
                and t["confChampPct"] + 0.1 >= t["sbAppearPct"]
                and t["sbAppearPct"] + 0.1 >= t["sbWinPct"]
            ):
                raise UpdaterError(f"Non-monotonic playoff probabilities for {ab}: {t}")

        tot_sb = round(sum(t["sbWinPct"] for t in all_teams.values()), 2)
        afc_s1 = round(sum(t["seed1Pct"] for t in all_teams.values() if t["conference"] == "AFC"), 2)
        nfc_s1 = round(sum(t["seed1Pct"] for t in all_teams.values() if t["conference"] == "NFC"), 2)
        report["teamsCount"] = len(all_teams)
        report["totalSbWinPct"] = tot_sb
        report["afcSeed1PctSum"] = afc_s1
        report["nfcSeed1PctSum"] = nfc_s1

        if abs(tot_sb - 100.0) > 0.35:
            raise UpdaterError(f"Total Super Bowl win % invariant violated: {tot_sb}% (expected 100.0% +/- 0.35%)")
        if abs(afc_s1 - 100.0) > 0.35:
            raise UpdaterError(f"AFC #1 seed % invariant violated: {afc_s1}%")
        if abs(nfc_s1 - 100.0) > 0.35:
            raise UpdaterError(f"NFC #1 seed % invariant violated: {nfc_s1}%")

        # Check SIM_ENGINE_STATE
        eng = parsed["engine"]
        if len(eng.get("rawTeams") or []) != 32:
            raise UpdaterError(f"__BILLS_SIM_ENGINE_STATE__.rawTeams must have 32 teams, got {len(eng.get('rawTeams') or [])}")
        for idx_t, row in enumerate(eng["rawTeams"]):
            if row[0] != ID_TO_ABBR[idx_t]:
                raise UpdaterError(
                    f"__BILLS_SIM_ENGINE_STATE__.rawTeams order mismatch at {idx_t}: {row[0]} != {ID_TO_ABBR[idx_t]}"
                )

    # Check local-path leaks inside injected payloads
    for key, obj in parsed.items():
        dumped = json.dumps(obj)
        for bad in ("/home/", "/Users/", "file:///", "C:\\\\"):
            if bad in dumped:
                report["leaksFound"].append(f"{key}:{bad}")
    if report["leaksFound"]:
        raise UpdaterError(f"Local-path leak detected in injected payloads: {report['leaksFound']}")

    # Check every <script> block syntax with `node --check`
    scripts = re.findall(r"<script\b[^>]*>(.*?)</script>", html, flags=re.IGNORECASE | re.DOTALL)
    report["scriptsChecked"] = len(scripts)
    if not scripts:
        raise UpdaterError("No <script> blocks found in candidate HTML!")

    node_bin = shutil.which("node")
    if run_node_checks and node_bin:
        with tempfile.TemporaryDirectory() as td:
            for idx_s, code in enumerate(scripts):
                js_path = Path(td) / f"script_{idx_s}.js"
                js_path.write_text(code, encoding="utf-8")
                proc = subprocess.run(
                    [node_bin, "--check", str(js_path)],
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                if proc.returncode != 0:
                    raise UpdaterError(
                        f"node --check failed on <script> #{idx_s}: {proc.stderr.strip()[:500]}"
                    )
            report["nodeSyntaxOk"] = True

            # Smoke test BillsSimEngine execution in Node with the injected state!
            engine_scripts = [
                s for s in scripts
                if "BillsSimEngine" in s and "runSimulation" in s and "document.getElementById" not in s
            ]
            state_scripts = [s for s in scripts if "__BILLS_SIM_ENGINE_STATE__" in s and "document.getElementById" not in s]
            if engine_scripts and state_scripts:
                smoke_js = Path(td) / "smoke.js"
                combined_scripts = (
                    state_scripts[0]
                    if engine_scripts[0] == state_scripts[0]
                    else (state_scripts[0] + "\n" + engine_scripts[0])
                )
                smoke_code = (
                    "globalThis.window = globalThis;\n"
                    + combined_scripts + "\n"
                    + "const eng = globalThis.BillsSimEngine || (typeof module === 'object' ? module.exports : null);\n"
                    + "if (!eng || typeof eng.runSimulation !== 'function') throw new Error('BillsSimEngine missing');\n"
                    + "const r = eng.runSimulation({ trials: 300 });\n"
                    + "if (!r || !r.bills || typeof r.bills.sbWinPct !== 'number' || Number.isNaN(r.bills.sbWinPct)) "
                    + "  throw new Error('Invalid BillsSimEngine result');\n"
                    + "console.log(JSON.stringify({ ok: true, bufSeed1: r.bills.seed1Pct, bufSb: r.bills.sbWinPct, ms: r.meta.elapsedMs }));\n"
                )
                smoke_js.write_text(smoke_code, encoding="utf-8")
                sproc = subprocess.run([node_bin, str(smoke_js)], capture_output=True, text=True, timeout=15)
                if sproc.returncode != 0:
                    raise UpdaterError(f"BillsSimEngine Node smoke test failed: {sproc.stderr.strip()[:500]}")
                report["nodeEngineSmokeOk"] = json.loads(sproc.stdout.strip().splitlines()[-1])

    return report


def atomic_write_text(target: Path, content: str) -> None:
    """Atomically write file via same-directory temp file + fsync + os.replace."""
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, target)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


# ---------------------------------------------------------------------------
# 7. CLI Entrypoint
# ---------------------------------------------------------------------------
def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    repo_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(
        description="Buffalo Bills Road to Super Bowl LXI — Automated Post-Game Updater"
    )
    parser.add_argument(
        "--index",
        type=Path,
        default=repo_root / "index.html",
        help="Path to index.html (default: <repo>/index.html)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch, simulate, and run all safety validators without modifying index.html",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force writing index.html even when canonical diff detects no game/odds change",
    )
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Validate sentinel blocks, JSON invariants, and JS syntax of index.html without fetching",
    )
    parser.add_argument(
        "--from-snapshot",
        type=Path,
        default=None,
        help="Load input data offline from a saved ESPN snapshot or curated post-game intel JSON",
    )
    parser.add_argument(
        "--save-snapshot",
        type=Path,
        default=None,
        help="Save raw live ESPN fetch bundle to JSON for offline replay/testing",
    )
    parser.add_argument(
        "--trials",
        type=int,
        default=DEFAULT_TRIALS,
        help=f"Baseline Monte Carlo trials (default: {DEFAULT_TRIALS})",
    )
    parser.add_argument(
        "--summary-json",
        type=Path,
        default=None,
        help="Optional path to write a concise run summary JSON (useful for CI/GitHub Step Summary)",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    t_start = time.perf_counter()

    if not args.index.is_file():
        print(f"ERROR: Target HTML file not found: {args.index}", file=sys.stderr)
        return 2

    html_orig = args.index.read_text(encoding="utf-8")

    # --verify-only mode
    if args.verify_only:
        try:
            vrep = validate_candidate_html(html_orig, require_sentinels=True, run_node_checks=True)
            print(f"STATUS: VERIFY_OK | teams={vrep['teamsCount']} | totalSB={vrep['totalSbWinPct']}% | "
                  f"afcS1={vrep['afcSeed1PctSum']}% | nfcS1={vrep['nfcSeed1PctSum']}% | "
                  f"scripts={vrep['scriptsChecked']} | nodeCheck={vrep['nodeSyntaxOk']} | "
                  f"engineSmoke={vrep['nodeEngineSmokeOk']}")
            return 0
        except UpdaterError as exc:
            print(f"STATUS: VERIFY_FAILED | {exc}", file=sys.stderr)
            return 1

    # Read existing embedded payloads to preserve curated editorial content
    old_data, old_sim, old_engine = extract_existing_data_fallback(html_orig)
    if old_data is None:
        print("ERROR: Could not extract existing window.__BILLS_DATA__ from index.html", file=sys.stderr)
        return 2

    has_all_sentinels = all(sm in html_orig and em in html_orig for sm, em, _ in MARKERS.values())
    if not has_all_sentinels and not args.dry_run:
        missing_m = [k for k, (sm, em, _) in MARKERS.items() if sm not in html_orig or em not in html_orig]
        print(
            f"ERROR: Missing sentinel markers in {args.index}: {missing_m}. "
            "Wire AUTO_UPDATE markers per updater-contract.md (or pass --dry-run to test engine).",
            file=sys.stderr,
        )
        return 2

    try:
        # 1. Ingest live ESPN data or snapshot
        if args.from_snapshot is not None:
            bundle = load_snapshot_bundle(args.from_snapshot, existing_data=old_data, existing_sim=old_sim)
        else:
            bundle = fetch_live_espn_bundle(existing_data=old_data, save_snapshot_path=args.save_snapshot)

        validate_ingested_bundle(bundle)
        now_utc = bundle["fetchedAtUtc"]

        # 2. Power ratings, H2H, playoff state
        teams = compute_power_ratings(bundle)
        h2h_pairs = build_h2h_pairs(bundle)
        rem_reg_games = [g for g in bundle["regGames"] if not g["completed"]]
        comp_reg_count = sum(1 for g in bundle["regGames"] if g["completed"])
        if bundle["sourceType"] == "snapshot_curated":
            comp_reg_count = 272 - len(rem_reg_games)
        playoff_state = extract_playoff_state(bundle, teams)
        base_seed = derive_deterministic_seed(teams, rem_reg_games, playoff_state)

        # 3. 20,000-trial Monte Carlo + Leverage + Sensitivity + Clinch Status
        sim_t0 = time.perf_counter()
        baseline = run_monte_carlo(
            teams, h2h_pairs, rem_reg_games, playoff_state,
            n_trials=args.trials, seed=base_seed,
        )
        leverage = compute_leverage_table(
            teams, h2h_pairs, rem_reg_games, playoff_state,
            baseline_teams=baseline["teams"], base_seed=base_seed,
            leverage_trials=min(LEVERAGE_TRIALS, args.trials),
        )
        sensitivity = compute_sensitivity_grid(
            teams, h2h_pairs, rem_reg_games, playoff_state,
            base_seed=base_seed, trials=min(SENSITIVITY_TRIALS, args.trials),
        )
        clinch_status = compute_bills_clinch_status(
            teams, h2h_pairs, rem_reg_games, baseline["teams"], playoff_state
        )
        trigger_gid = clinch_status.get("nextClinchTriggerGameId")
        for r in leverage:
            r["isClinchTrigger"] = bool(trigger_gid and r["gameId"] == trigger_gid)
        sim_elapsed = time.perf_counter() - sim_t0

        # 4. Merge BILLS_DATA + calibrate + build SIM_VERIFIED & SIM_ENGINE_STATE
        new_data = merge_bills_data(
            existing_data=old_data,
            bundle=bundle,
            teams=teams,
            baseline=baseline,
            clinch_status=clinch_status,
            playoff_state=playoff_state,
            now_utc=now_utc,
        )
        calibration = run_retrospective_calibration(teams, new_data["schedule"])
        new_sim = build_sim_verified(
            teams=teams,
            rem_reg_games=rem_reg_games,
            playoff_state=playoff_state,
            baseline=baseline,
            leverage=leverage,
            calibration=calibration,
            sensitivity=sensitivity,
            clinch_status=clinch_status,
            next_game=new_data.get("nextGame"),
            n_trials=args.trials,
            base_seed=base_seed,
            elapsed_sec=sim_elapsed,
            now_utc=now_utc,
            source_label=bundle["sourceType"],
            completed_reg_count=comp_reg_count,
        )
        new_engine = build_sim_engine_state(
            teams=teams,
            h2h_pairs=h2h_pairs,
            rem_reg_games=rem_reg_games,
            playoff_state=playoff_state,
            leverage=leverage,
            sim_verified=new_sim,
            base_seed=base_seed,
            now_utc=now_utc,
        )

        # 5. Canonical diff check
        changed, diff_reasons = has_meaningful_diff(
            old_data, old_sim, old_engine, new_data, new_sim, new_engine
        )

        # 6. Inject & validate candidate HTML
        if has_all_sentinels:
            candidate_html = inject_all_sentinels(html_orig, new_data, new_sim, new_engine)
            vrep = validate_candidate_html(candidate_html, require_sentinels=True, run_node_checks=True)
        else:
            # Dry-run on pre-sentinel HTML: construct synthetic sentinel wrapper to run full validator!
            synth_html = (
                "<!doctype html><html><body><script>\n"
                f"{MARKERS['data'][0]}\n{MARKERS['data'][2]} = {js_safe_json(new_data)};\n{MARKERS['data'][1]}\n"
                f"{MARKERS['sim'][0]}\n{MARKERS['sim'][2]} = {js_safe_json(new_sim)};\n{MARKERS['sim'][1]}\n"
                f"{MARKERS['engine'][0]}\n{MARKERS['engine'][2]} = {js_safe_json(new_engine)};\n{MARKERS['engine'][1]}\n"
                "</script></body></html>"
            )
            candidate_html = html_orig
            vrep = validate_candidate_html(synth_html, require_sentinels=True, run_node_checks=True)

        total_elapsed = time.perf_counter() - t_start
        buf_b = new_sim["billsSummary"]
        cal_loo = calibration["leaveOneOutMetrics"]
        top_lev = leverage[0] if leverage else None

        status_str = "DRY_RUN_OK"
        wrote_file = False
        if not args.dry_run:
            if changed or args.force:
                atomic_write_text(args.index, candidate_html)
                wrote_file = True
                status_str = "UPDATED" if changed else "FORCED_UPDATE"
            else:
                status_str = "NO_CHANGES"

        # Structured summary report
        summary_out = {
            "status": status_str,
            "wroteFile": wrote_file,
            "changed": changed,
            "diffReasons": diff_reasons,
            "source": bundle["sourceType"],
            "asOfUtc": now_utc,
            "seasonPhase": playoff_state["seasonPhase"],
            "completedRegSeasonGames": comp_reg_count,
            "remainingRegSeasonGames": len(rem_reg_games),
            "bills": {
                "record": buf_b["currentRecord"],
                "seed": teams["BUF"]["espnSeed"],
                "rating": buf_b["rating"],
                "elo": buf_b["elo"],
                "seed1Pct": buf_b["seed1Pct"],
                "confChampPct": buf_b["confChampPct"],
                "sbAppearPct": buf_b["sbAppearPct"],
                "sbWinPct": buf_b["sbWinPct"],
                "clinchHeadline": clinch_status["clinchHeadline"],
                "magicNumberSeed1": clinch_status["magicNumberSeed1"],
            },
            "nextGame": new_data.get("nextGame"),
            "latestCompletedGame": new_data.get("latestCompletedGame"),
            "topLeverageGame": top_lev,
            "calibrationLOO": {
                "gamesEvaluated": calibration["gamesEvaluated"],
                "brierScore": cal_loo["brierScore"],
                "accuracy": cal_loo["accuracy"],
                "expectedWins": cal_loo["expectedWins"],
            },
            "validation": vrep,
            "timingsSec": {
                "fetch": bundle.get("fetchSeconds", 0.0),
                "simulation": round(sim_elapsed, 2),
                "total": round(total_elapsed, 2),
            },
        }

        if args.summary_json is not None:
            args.summary_json.parent.mkdir(parents=True, exist_ok=True)
            args.summary_json.write_text(json.dumps(summary_out, indent=2), encoding="utf-8")

        print("=" * 78)
        print(f"STATUS: {status_str} | Source: {bundle['sourceType']} | Sync: {now_utc}")
        print(f"Season: {playoff_state['seasonPhase'].upper()} ({comp_reg_count}/272 reg final, {len(rem_reg_games)} left) | "
              f"Runtime: {total_elapsed:.2f}s (fetch={bundle.get('fetchSeconds', 0.0):.2f}s, sim={sim_elapsed:.2f}s)")
        print(f"BUF: {buf_b['currentRecord']} (#{teams['BUF']['espnSeed']} AFC) | Rtg={buf_b['rating']:+.3f} (Elo {buf_b['elo']:.1f}) | "
              f"#1 Seed={buf_b['seed1Pct']}% | AFCCG={buf_b['confChampPct']}% | SB App={buf_b['sbAppearPct']}% | SB Win={buf_b['sbWinPct']}%")
        print(f"Clinch: {clinch_status['clinchHeadline']}")
        if new_data.get("nextGame"):
            ng = new_data["nextGame"]
            print(f"Next Game: {ng['shortTitle']} ({ng['date']} {ng['timeET']} ET, {ng['network']}) | "
                  f"Model BUF Win={ng['billsWinProbPct']}% (Spread {ng['modelSpreadBuf']:+.1f})")
        if top_lev:
            print(f"Top Leverage Game: {top_lev['label']} (Root {top_lev['billsRootFor']} | "
                  f"#1 Seed Swing {top_lev['swing']['seed1DeltaPct']:+.2f}%, SB Win Swing {top_lev['swing']['sbWinDeltaPct']:+.2f}%)")
        print(f"Calibration ({calibration['gamesEvaluated']}g LOO): Brier={cal_loo['brierScore']:.4f} | "
              f"Acc={cal_loo['accuracy']} | ExpWins={cal_loo['expectedWins']:.2f}")
        print(f"Validator: teams={vrep['teamsCount']} | sumSB={vrep['totalSbWinPct']}% | "
              f"afcS1={vrep['afcSeed1PctSum']}% | nfcS1={vrep['nfcSeed1PctSum']}% | "
              f"nodeSyntax={vrep['nodeSyntaxOk']} | engineSmoke={vrep['nodeEngineSmokeOk']}")
        if diff_reasons:
            print(f"Diff Reasons: {', '.join(diff_reasons)}")
        print("=" * 78)
        return 0

    except UpdaterError as exc:
        print(f"STATUS: ABORTED_SAFE | {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
