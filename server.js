'use strict';

const http = require('http');
const fs = require('fs');
const path = require('path');
const zlib = require('zlib');
const crypto = require('crypto');

const PORT = Number(process.env.PORT) || 8080;
const HOST = process.env.K_SERVICE ? '0.0.0.0' : '127.0.0.1';
const INDEX_PATH = path.join(__dirname, 'index.html');

const RAW_UPSTREAM = process.env.UPSTREAM_INDEX_URL ?? process.env.SYNC_URL ?? 'https://raw.githubusercontent.com/anoojanv/bills-road-to-superbowl/main/index.html';
const UPSTREAM_INDEX_URL = /^(off|false|none|disabled|0)$/i.test(String(RAW_UPSTREAM).trim())
  ? ''
  : String(RAW_UPSTREAM).trim();
const REFRESH_TTL_MS = Math.max(15000, Number(process.env.SYNC_TTL_MS) || 5 * 60 * 1000);
const ERROR_BACKOFF_MS = 60 * 1000;
const FETCH_TIMEOUT_MS = 4500;

const SECURITY_HEADERS = Object.freeze({
  'Content-Security-Policy':
    "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self' data: https://i.ytimg.com; font-src 'self' data:; frame-src https://www.youtube-nocookie.com https://www.youtube.com; connect-src 'self'; frame-ancestors 'self';",
  'Referrer-Policy': 'strict-origin-when-cross-origin',
  'X-Content-Type-Options': 'nosniff',
  'X-Frame-Options': 'SAMEORIGIN',
  'Permissions-Policy': 'camera=(), microphone=(), geolocation=()',
  'Cache-Control': 'public, max-age=0, must-revalidate',
});

const JSON_SECURITY_HEADERS = Object.freeze({
  'Content-Type': 'application/json; charset=utf-8',
  'Cache-Control': 'no-store',
  'Referrer-Policy': 'strict-origin-when-cross-origin',
  'X-Content-Type-Options': 'nosniff',
  'X-Frame-Options': 'SAMEORIGIN',
  'Permissions-Policy': 'camera=(), microphone=(), geolocation=()',
});

const SVG_SECURITY_HEADERS = Object.freeze({
  'Content-Type': 'image/svg+xml; charset=utf-8',
  'Referrer-Policy': 'strict-origin-when-cross-origin',
  'X-Content-Type-Options': 'nosniff',
  'X-Frame-Options': 'SAMEORIGIN',
  'Permissions-Policy': 'camera=(), microphone=(), geolocation=()',
});

// Rigid architectural Charging Buffalo SVG icon (6px corner radius, warm alabaster + Bills Royal + Charging Red)
const FAVICON_SVG = [
  '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">',
  '<rect x="2" y="2" width="60" height="60" rx="8" fill="#FAF8F4" stroke="#00338D" stroke-width="3"/>',
  '<rect x="2" y="2" width="60" height="6" rx="2" fill="#00338D"/>',
  '<rect x="2" y="2" width="18" height="6" rx="2" fill="#C60C30"/>',
  '<g transform="translate(8 19) scale(1.2)">',
  '<path d="M4 17.5C5.2 12.6 8.3 8.1 13.3 6.2C17.2 4.7 22.8 4.4 27.6 5.6C31.2 6.5 34.4 8.5 36.4 11.4C35.2 13.7 33.4 15.6 31.3 16.9L30.1 20.6H26.4L27.1 16.9H21.2L20.1 20.6H16.4L17.1 16.5L11.4 17.3L9.9 20.6H6.2L7.3 17.5H4Z" fill="#00338D"/>',
  '<path d="M3.5 11.4L36.8 6.4" stroke="#C60C30" stroke-width="2.6" stroke-linecap="round"/>',
  '</g>',
  '</svg>',
].join('');
const FAVICON_BUF = Buffer.from(FAVICON_SVG, 'utf8');

const SENTINEL_SPECS = [
  ['/* AUTO_UPDATE:BILLS_DATA_START */', '/* AUTO_UPDATE:BILLS_DATA_END */', 'window.__BILLS_DATA__'],
  ['/* AUTO_UPDATE:SIM_VERIFIED_START */', '/* AUTO_UPDATE:SIM_VERIFIED_END */', 'window.__BILLS_SIM_VERIFIED__'],
  ['/* AUTO_UPDATE:SIM_ENGINE_STATE_START */', '/* AUTO_UPDATE:SIM_ENGINE_STATE_END */', 'window.__BILLS_SIM_ENGINE_STATE__'],
];

function escapeXml(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function escapeAttr(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/"/g, '&quot;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

function countOccurrences(haystack, needle) {
  let count = 0;
  let pos = 0;
  while (true) {
    const idx = haystack.indexOf(needle, pos);
    if (idx === -1) return count;
    count++;
    pos = idx + needle.length;
  }
}

function extractSentinelJson(htmlText, startMarker, endMarker, varName) {
  if (countOccurrences(htmlText, startMarker) !== 1 || countOccurrences(htmlText, endMarker) !== 1) {
    return null;
  }
  const sIdx = htmlText.indexOf(startMarker);
  const eIdx = htmlText.indexOf(endMarker);
  if (sIdx === -1 || eIdx === -1 || eIdx <= sIdx) return null;
  const block = htmlText.slice(sIdx + startMarker.length, eIdx).trim();
  const eqIdx = block.indexOf(varName);
  if (eqIdx === -1) return null;
  const braceStart = block.indexOf('{', eqIdx);
  const braceEnd = block.lastIndexOf('}');
  if (braceStart === -1 || braceEnd === -1 || braceEnd <= braceStart) return null;
  const rawJson = block.slice(braceStart, braceEnd + 1).replace(/<\\\//g, '</');
  return JSON.parse(rawJson);
}

function formatEditorialDateUtc(isoStr) {
  const months = [
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
  ];
  const d = isoStr ? new Date(isoStr) : null;
  if (!d || Number.isNaN(d.getTime())) return 'January 2, 2027';
  return `${months[d.getUTCMonth()]} ${d.getUTCDate()}, ${d.getUTCFullYear()}`;
}

function extractSnapshotMeta(htmlText) {
  const data = extractSentinelJson(htmlText, ...SENTINEL_SPECS[0]);
  const sim = extractSentinelJson(htmlText, ...SENTINEL_SPECS[1]);
  const eng = extractSentinelJson(htmlText, ...SENTINEL_SPECS[2]);

  if (!data || !sim || !eng) {
    throw new Error('Missing or unparseable AUTO_UPDATE sentinel block');
  }
  const teamCount = Object.keys(sim.allTeams || {}).length;
  if (teamCount !== 32) {
    throw new Error(`Invalid team count in __BILLS_SIM_VERIFIED__: ${teamCount}`);
  }
  const lastSyncedUtc = data.lastSyncedUtc || sim?.meta?.generatedAtUTC || null;
  if (!lastSyncedUtc || Number.isNaN(Date.parse(lastSyncedUtc))) {
    throw new Error(`Invalid lastSyncedUtc: ${lastSyncedUtc}`);
  }

  const s26 = data.season2026 || {};
  const bs = sim.billsSummary || {};
  const cs = bs.clinchStatus || {};
  const ng = data.nextGame || null;
  const calRoot = sim.calibration || {};
  const calLoo = calRoot.leaveOneOutMetrics || null;
  const rr = data.rushingRace || null;

  const statusPayload = {
    status: 'ok',
    app: 'bills-road-to-superbowl',
    season: s26.season || 2026,
    seasonPhase: s26.seasonPhase || 'REGULAR',
    currentWeek: s26.currentWeek || null,
    completedRegSeasonGames: s26.completedRegSeasonGames ?? null,
    remainingRegSeasonGames: s26.remainingRegSeasonGames ?? null,
    lastSyncedUtc,
    bills: {
      record: s26.billsRecord || bs.currentRecord || null,
      seed: s26.billsSeed ?? cs.billsAfcSeed ?? null,
      streak: s26.billsStreak || null,
      pointDiff: s26.billsPointDiff ?? bs.pd ?? null,
      elo: bs.elo ?? null,
      rating: bs.rating ?? null,
      avgWins: bs.avgWins ?? null,
      seed1Pct: bs.seed1Pct ?? s26.seed1ProbPct ?? null,
      confChampPct: bs.confChampPct ?? null,
      sbAppearPct: bs.sbAppearPct ?? null,
      sbWinPct: bs.sbWinPct ?? s26.sbWinProbPct ?? null,
      clinchedPlayoffs: Boolean(s26.clinchedPlayoffs ?? bs.clinchedPlayoffs),
      clinchedDivision: Boolean(s26.clinchedDivision ?? bs.clinchedDiv),
      clinchedFirstRoundBye: Boolean(s26.clinchedFirstRoundBye ?? cs.billsSeed1Clinched),
      magicNumberSeed1: s26.magicNumberSeed1 ?? cs.magicNumberSeed1 ?? null,
      clinchHeadline: s26.clinchHeadline || cs.clinchHeadline || null,
      clinchDetail: s26.clinchDetail || cs.clinchDetail || null,
    },
    nextGame: ng
      ? {
          gameId: ng.gameId || null,
          shortTitle: ng.shortTitle || null,
          opponent: ng.opponent || null,
          opponentAbbr: ng.opponentAbbr || null,
          opponentRecord: ng.opponentRecord || null,
          kickoffUtc: ng.kickoffUtc || null,
          network: ng.network || null,
          spread: ng.spread || null,
          overUnder: ng.overUnder ?? null,
          billsWinProbPct: ng.billsWinProbPct ?? null,
        }
      : null,
    calibration: calLoo || calRoot.gamesEvaluated != null
      ? {
          brierScore: calLoo?.brierScore ?? null,
          gamesEvaluated: calRoot.gamesEvaluated ?? calLoo?.gamesEvaluated ?? null,
        }
      : null,
    rushingLeader: rr && Array.isArray(rr.top4) && rr.top4.length
      ? {
          leader: rr.top4[0].name,
          leaderAbbr: rr.top4[0].abbr,
          leaderYards: rr.top4[0].yards,
          cookRank: (rr.top4.find((r) => r.abbr === 'BUF') || {}).rank ?? null,
          cookYards: (rr.top4.find((r) => r.abbr === 'BUF') || {}).yards ?? null,
        }
      : null,
  };

  return { statusPayload, lastSyncedUtc };
}

function buildDynamicOgCardSvg(statusPayload) {
  const b = statusPayload.bills || {};
  const ng = statusPayload.nextGame || null;
  const rec = String(b.record || '13-2').replace(/-/g, '–');
  const sbPct = typeof b.sbWinPct === 'number' ? `${b.sbWinPct.toFixed(1)}%` : '27.1%';
  const s1Pct = typeof b.seed1Pct === 'number' ? `${b.seed1Pct.toFixed(1)}%` : '98.4%';
  const clinched = Boolean(b.clinchedFirstRoundBye);
  const dateLbl = formatEditorialDateUtc(statusPayload.lastSyncedUtc);

  const kicker = clinched
    ? 'AFC NO. 1 SEED CLINCHED · FIRST-ROUND BYE LOCKED'
    : `ORCHARD PARK, N.Y. · ${dateLbl.toUpperCase()} · MAGIC NUMBER ${b.magicNumberSeed1 ?? 1}`;
  const headlineA = clinched ? 'The AFC Runs Through' : 'One Win From';
  const headlineB = 'Orchard Park.';
  const subLine = clinched
    ? `Buffalo (${rec}) locks home-field advantage at New Highmark Stadium — ${sbPct} Super Bowl LXI favorite.`
    : ng && ng.shortTitle
      ? `Buffalo (${rec}) leads the NFL at ${sbPct} Super Bowl LXI odds · Next up: ${ng.shortTitle} (${ng.network || 'CBS'})`
      : `Buffalo (${rec}) leads the NFL at ${sbPct} Super Bowl LXI odds through New Highmark Stadium.`;

  return [
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 630" width="1200" height="630">',
    '<defs>',
    '<linearGradient id="bgPaper" x1="0" y1="0" x2="1" y2="1">',
    '<stop offset="0%" stop-color="#FAF8F4"/>',
    '<stop offset="56%" stop-color="#F6F3EC"/>',
    '<stop offset="100%" stop-color="#EDF2FA"/>',
    '</linearGradient>',
    '<linearGradient id="yardRule" x1="0" y1="0" x2="1" y2="0">',
    '<stop offset="0%" stop-color="#00338D"/>',
    '<stop offset="52%" stop-color="#0044B8"/>',
    '<stop offset="78%" stop-color="#C60C30"/>',
    '<stop offset="100%" stop-color="#C89222"/>',
    '</linearGradient>',
    '<linearGradient id="glassPlate" x1="0" y1="0" x2="0" y2="1">',
    '<stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.92"/>',
    '<stop offset="100%" stop-color="#EDF4FD" stop-opacity="0.72"/>',
    '</linearGradient>',
    '</defs>',
    '<rect width="1200" height="630" fill="url(#bgPaper)"/>',
    '<rect x="0" y="0" width="1200" height="8" fill="url(#yardRule)"/>',
    '<rect x="28" y="28" width="1144" height="574" rx="6" fill="none" stroke="rgba(0,51,141,0.16)" stroke-width="1.5"/>',
    // Ghost architectural watermark
    '<text x="1142" y="268" text-anchor="end" font-family="Georgia, serif" font-weight="700" font-size="208" fill="rgba(0,51,141,0.048)" letter-spacing="-4">LXI</text>',
    // Top crest & masthead bar
    '<g transform="translate(72 64)">',
    '<path d="M4 17.5C5.2 12.6 8.3 8.1 13.3 6.2C17.2 4.7 22.8 4.4 27.6 5.6C31.2 6.5 34.4 8.5 36.4 11.4C35.2 13.7 33.4 15.6 31.3 16.9L30.1 20.6H26.4L27.1 16.9H21.2L20.1 20.6H16.4L17.1 16.5L11.4 17.3L9.9 20.6H6.2L7.3 17.5H4Z" fill="#00338D" transform="scale(1.45)"/>',
    '<path d="M3.5 11.4L36.8 6.4" stroke="#C60C30" stroke-width="2.5" stroke-linecap="round" transform="scale(1.45)"/>',
    '<text x="72" y="24" font-family="Georgia, serif" font-weight="700" font-size="22" fill="#14171F" letter-spacing="0.4">BUFFALO BILLS · THE ROAD TO SUPER BOWL LXI</text>',
    '</g>',
    // Kicker glass badge
    `<rect x="72" y="128" width="${clinched ? 580 : 660}" height="34" rx="4" fill="url(#glassPlate)" stroke="${clinched ? '#C89222' : 'rgba(0,51,141,0.22)'}" stroke-width="1.2"/>`,
    `<rect x="72" y="128" width="4" height="34" rx="1" fill="${clinched ? '#C89222' : '#00338D'}"/>`,
    `<text x="90" y="150" font-family="-apple-system, BlinkMacSystemFont, Arial, sans-serif" font-weight="700" font-size="14" fill="${clinched ? '#A67412' : '#00338D'}" letter-spacing="1.4">${escapeXml(kicker)}</text>`,
    // Monumental Serif Headline
    `<text x="72" y="248" font-family="Georgia, serif" font-weight="700" font-size="78" fill="#14171F" letter-spacing="-1.6">${escapeXml(headlineA)}</text>`,
    `<text x="72" y="332" font-family="Georgia, serif" font-style="italic" font-weight="700" font-size="82" fill="#00338D" letter-spacing="-1.4">${escapeXml(headlineB)}</text>`,
    // Standfirst
    `<text x="72" y="384" font-family="-apple-system, BlinkMacSystemFont, Arial, sans-serif" font-weight="400" font-size="22" fill="#2E3440">${escapeXml(subLine)}</text>`,
    // 3 Architectural Glass Metric Plates
    '<g transform="translate(72 426)">',
    // Card 1: Record
    '<rect x="0" y="0" width="332" height="122" rx="5" fill="url(#glassPlate)" stroke="rgba(0,51,141,0.18)" stroke-width="1.2"/>',
    '<rect x="0" y="0" width="332" height="3" fill="#00338D"/>',
    `<text x="24" y="58" font-family="Georgia, serif" font-weight="700" font-size="46" fill="#14171F">${escapeXml(rec)}</text>`,
    '<text x="24" y="86" font-family="-apple-system, Arial, sans-serif" font-weight="700" font-size="14" fill="#2E3440" letter-spacing="0.8">2026 RECORD</text>',
    `<text x="24" y="106" font-family="-apple-system, Arial, sans-serif" font-size="13" fill="#5A6070">AFC East Champions · ${escapeXml((b.pointDiff ?? 119) >= 0 ? `+${b.pointDiff ?? 119}` : String(b.pointDiff))} PD</text>`,
    // Card 2: AFC #1 Seed
    '<rect x="360" y="0" width="332" height="122" rx="5" fill="url(#glassPlate)" stroke="rgba(0,51,141,0.18)" stroke-width="1.2"/>',
    `<rect x="360" y="0" width="332" height="3" fill="${clinched ? '#C89222' : '#0044B8'}"/>`,
    `<text x="384" y="58" font-family="Georgia, serif" font-weight="700" font-size="46" fill="${clinched ? '#A67412' : '#00338D'}">${escapeXml(clinched ? 'LOCKED' : s1Pct)}</text>`,
    '<text x="384" y="86" font-family="-apple-system, Arial, sans-serif" font-weight="700" font-size="14" fill="#2E3440" letter-spacing="0.8">AFC NO. 1 SEED</text>',
    `<text x="384" y="106" font-family="-apple-system, Arial, sans-serif" font-size="13" fill="#5A6070">${escapeXml(clinched ? 'First-Round Bye · Home Through AFCCG' : `Magic Number ${b.magicNumberSeed1 ?? 1} · Home-Field Track`)}</text>`,
    // Card 3: Win Super Bowl LXI
    '<rect x="720" y="0" width="336" height="122" rx="5" fill="url(#glassPlate)" stroke="rgba(166,116,18,0.34)" stroke-width="1.2"/>',
    '<rect x="720" y="0" width="336" height="3" fill="#C89222"/>',
    `<text x="744" y="58" font-family="Georgia, serif" font-weight="700" font-size="46" fill="#A67412">${escapeXml(sbPct)}</text>`,
    '<text x="744" y="86" font-family="-apple-system, Arial, sans-serif" font-weight="700" font-size="14" fill="#2E3440" letter-spacing="0.8">WIN SUPER BOWL LXI</text>',
    '<text x="744" y="106" font-family="-apple-system, Arial, sans-serif" font-size="13" fill="#5A6070">SoFi Stadium · Feb 14, 2027 · 20,000-Trial Forecast</text>',
    '</g>',
    // Bottom footer rule
    '<text x="72" y="582" font-family="-apple-system, Arial, sans-serif" font-weight="600" font-size="14" fill="#5A6070">bills-superbowl-lxi.cloud.run · New Highmark Stadium Inaugural Season</text>',
    `<text x="1128" y="582" text-anchor="end" font-family="-apple-system, Arial, sans-serif" font-weight="600" font-size="14" fill="#00338D">Live Auto-Synced · ${escapeXml(dateLbl)}</text>`,
    '</svg>',
  ].join('');
}

function hydrateHeadSocialMeta(htmlText, statusPayload) {
  const b = statusPayload.bills || {};
  const rec = String(b.record || '13-2').replace(/-/g, '–');
  const sbPct = typeof b.sbWinPct === 'number' ? `${b.sbWinPct.toFixed(1)}%` : '27.1%';
  const s1Pct = typeof b.seed1Pct === 'number' ? `${b.seed1Pct.toFixed(1)}%` : '98.4%';
  const clinched = Boolean(b.clinchedFirstRoundBye);

  const ogTitle = clinched
    ? `Buffalo Bills (${rec}) — AFC #1 Seed Clinched · ${sbPct} Super Bowl LXI Favorite`
    : `Buffalo Bills (${rec}) — ${sbPct} Super Bowl LXI Favorite · ${s1Pct} AFC #1 Seed`;
  const ogDesc = clinched
    ? `The AFC runs through New Highmark Stadium. Track Buffalo (${rec}) with interactive 3D stadium architecture, live 14-team playoff bracket, and 20,000-trial Super Bowl LXI projections.`
    : `Interactive editorial feature tracking the ${rec} Buffalo Bills through New Highmark Stadium's inaugural season — ${s1Pct} AFC No. 1 seed odds and ${sbPct} Super Bowl LXI forecast.`;

  const setMeta = (src, attrName, attrVal, newContent) => {
    const re = new RegExp(`(<meta\\s+${attrName}="${attrVal}"\\s+content=")([^"]*)("[^>]*>)`, 'i');
    return src.replace(re, `$1${escapeAttr(newContent)}$3`);
  };

  let out = htmlText;
  out = setMeta(out, 'property', 'og:title', ogTitle);
  out = setMeta(out, 'property', 'og:description', ogDesc);
  out = setMeta(out, 'name', 'twitter:title', ogTitle);
  out = setMeta(out, 'name', 'twitter:description', ogDesc);
  return out;
}

function buildSnapshot(rawBuf, syncSource, upstreamEtag, syncedAtUtc) {
  const rawText = rawBuf.toString('utf8');
  if (rawBuf.length < 100000 || rawBuf.length > 3000000) {
    throw new Error(`HTML byte size out of bounds: ${rawBuf.length}`);
  }
  const headSlice = rawText.slice(0, 256).toLowerCase();
  if (!headSlice.includes('<!doctype html>') || !rawText.toLowerCase().includes('</html>')) {
    throw new Error('Candidate document missing valid HTML boundaries');
  }

  const { statusPayload, lastSyncedUtc } = extractSnapshotMeta(rawText);
  const hydratedText = hydrateHeadSocialMeta(rawText, statusPayload);
  const htmlBuf = Buffer.from(hydratedText, 'utf8');
  const gzipBuf = zlib.gzipSync(htmlBuf, { level: zlib.constants.Z_BEST_COMPRESSION });
  const sha256 = crypto.createHash('sha256').update(htmlBuf).digest('hex');
  const etag = `"${sha256.slice(0, 16)}"`;
  const ogSvgBuf = Buffer.from(buildDynamicOgCardSvg(statusPayload), 'utf8');

  const snapshot = {
    htmlBuf,
    gzipBuf,
    ogSvgBuf,
    sha256,
    etag,
    lastSyncedUtc,
    syncSource,
    upstreamEtag: upstreamEtag || null,
    syncedAtUtc: syncedAtUtc || new Date().toISOString(),
    lastRefreshCheckUtc: null,
    statusPayload,
    statusBuf: null,
  };
  rebuildStatusBuffer(snapshot);
  return snapshot;
}

function rebuildStatusBuffer(snapshot) {
  const full = {
    ...snapshot.statusPayload,
    syncSource: snapshot.syncSource,
    serverSyncedAtUtc: snapshot.syncedAtUtc,
    lastRefreshCheckUtc: snapshot.lastRefreshCheckUtc,
    contentSha256: snapshot.sha256.slice(0, 12),
    upstreamEtag: snapshot.upstreamEtag,
  };
  snapshot.statusBuf = Buffer.from(JSON.stringify(full), 'utf8');
}

// Instant 0ms cold-start boot from bundled index.html
let activeSnapshot = buildSnapshot(fs.readFileSync(INDEX_PATH), 'bundled', null, new Date().toISOString());
const healthPayloadBuf = Buffer.from(JSON.stringify({ status: 'ok' }), 'utf8');

let lastCheckMs = 0;
let nextAllowedCheckMs = 0;
let inflightRefresh = null;

function maybeRefresh(force = false) {
  if (!UPSTREAM_INDEX_URL) return null;
  if (inflightRefresh) return inflightRefresh;
  const now = Date.now();
  if (!force && (now - lastCheckMs < REFRESH_TTL_MS || now < nextAllowedCheckMs)) {
    return null;
  }

  inflightRefresh = (async () => {
    const startedMs = Date.now();
    lastCheckMs = startedMs;
    const headers = {
      'User-Agent': 'bills-road-to-superbowl/11.0',
      Accept: 'text/html,application/xhtml+xml;q=0.9,*/*;q=0.8',
    };
    if (activeSnapshot.upstreamEtag) {
      headers['If-None-Match'] = activeSnapshot.upstreamEtag;
    }

    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), FETCH_TIMEOUT_MS);
    try {
      const resp = await fetch(UPSTREAM_INDEX_URL, {
        method: 'GET',
        headers,
        signal: ctrl.signal,
        redirect: 'follow',
      });
      const checkIso = new Date().toISOString();

      if (resp.status === 304) {
        activeSnapshot.lastRefreshCheckUtc = checkIso;
        rebuildStatusBuffer(activeSnapshot);
        return { changed: false, status: 304 };
      }
      if (resp.status !== 200) {
        nextAllowedCheckMs = Date.now() + ERROR_BACKOFF_MS;
        return { changed: false, status: resp.status };
      }

      const arrBuf = await resp.arrayBuffer();
      const candBuf = Buffer.from(arrBuf);
      const nextEtag = resp.headers.get('etag') || null;
      const candSnap = buildSnapshot(candBuf, 'remote', nextEtag, checkIso);
      candSnap.lastRefreshCheckUtc = checkIso;

      // Monotonic freshness guard: never regress to an older data snapshot
      const curTs = Date.parse(activeSnapshot.lastSyncedUtc);
      const nxtTs = Date.parse(candSnap.lastSyncedUtc);
      if (Number.isFinite(curTs) && Number.isFinite(nxtTs) && nxtTs < curTs) {
        activeSnapshot.lastRefreshCheckUtc = checkIso;
        rebuildStatusBuffer(activeSnapshot);
        return { changed: false, rejected: 'older_timestamp' };
      }

      // Skip swap if identical bytes and already synced remotely
      if (candSnap.sha256 === activeSnapshot.sha256) {
        activeSnapshot.upstreamEtag = nextEtag || activeSnapshot.upstreamEtag;
        activeSnapshot.lastRefreshCheckUtc = checkIso;
        rebuildStatusBuffer(activeSnapshot);
        return { changed: false, status: 200, identical: true };
      }

      rebuildStatusBuffer(candSnap);
      activeSnapshot = candSnap;
      console.log(
        `[auto-sync] Swapped live index.html (source=remote, lastSyncedUtc=${candSnap.lastSyncedUtc}, sha=${candSnap.sha256.slice(0, 12)})`
      );
      return { changed: true, lastSyncedUtc: candSnap.lastSyncedUtc };
    } catch (err) {
      nextAllowedCheckMs = Date.now() + ERROR_BACKOFF_MS;
      if (err && err.name !== 'AbortError') {
        console.warn(`[auto-sync] Non-fatal upstream check skipped (${err.message}); continuing with ${activeSnapshot.syncSource} snapshot`);
      }
      return { changed: false, error: err ? err.message : 'fetch_failed' };
    } finally {
      clearTimeout(timer);
      inflightRefresh = null;
    }
  })();

  return inflightRefresh;
}

function acceptsGzip(req) {
  const enc = req.headers['accept-encoding'];
  return typeof enc === 'string' && /\bgzip\b/i.test(enc);
}

function etagMatches(req, etag) {
  const inm = req.headers['if-none-match'];
  if (!inm || !etag) return false;
  return inm.split(',').some((tag) => {
    const cleaned = tag.trim().replace(/^W\//, '');
    return cleaned === '*' || cleaned === etag;
  });
}

const server = http.createServer((req, res) => {
  const method = req.method || 'GET';
  if (method !== 'GET' && method !== 'HEAD') {
    res.writeHead(405, { ...JSON_SECURITY_HEADERS, Allow: 'GET, HEAD' });
    res.end(JSON.stringify({ error: 'Method Not Allowed' }));
    return;
  }

  let pathname = '/';
  try {
    pathname = new URL(req.url || '/', 'http://localhost').pathname;
  } catch (_) {
    pathname = '/';
  }

  if (pathname === '/healthz') {
    res.writeHead(200, {
      ...JSON_SECURITY_HEADERS,
      'Content-Length': healthPayloadBuf.length,
    });
    res.end(method === 'HEAD' ? undefined : healthPayloadBuf);
    return;
  }

  if (pathname === '/api/status') {
    maybeRefresh(false);
    const snap = activeSnapshot;
    res.writeHead(200, {
      ...JSON_SECURITY_HEADERS,
      'Content-Length': snap.statusBuf.length,
    });
    res.end(method === 'HEAD' ? undefined : snap.statusBuf);
    return;
  }

  if (pathname === '/' || pathname === '/index.html') {
    maybeRefresh(false);
    const snap = activeSnapshot;
    if (etagMatches(req, snap.etag)) {
      res.writeHead(304, {
        ...SECURITY_HEADERS,
        ETag: snap.etag,
        Vary: 'Accept-Encoding',
      });
      res.end();
      return;
    }

    const useGzip = acceptsGzip(req);
    const body = useGzip ? snap.gzipBuf : snap.htmlBuf;
    const headers = {
      ...SECURITY_HEADERS,
      'Content-Type': 'text/html; charset=utf-8',
      ETag: snap.etag,
      Vary: 'Accept-Encoding',
      'Content-Length': body.length,
    };
    if (useGzip) {
      headers['Content-Encoding'] = 'gzip';
    }
    res.writeHead(200, headers);
    res.end(method === 'HEAD' ? undefined : body);
    return;
  }

  if (pathname === '/favicon.ico' || pathname === '/favicon.svg') {
    res.writeHead(200, {
      ...SVG_SECURITY_HEADERS,
      'Cache-Control': 'public, max-age=86400',
      'Content-Length': FAVICON_BUF.length,
    });
    res.end(method === 'HEAD' ? undefined : FAVICON_BUF);
    return;
  }

  if (pathname === '/og-card.svg') {
    maybeRefresh(false);
    const snap = activeSnapshot;
    res.writeHead(200, {
      ...SVG_SECURITY_HEADERS,
      'Cache-Control': 'public, max-age=300, must-revalidate',
      ETag: `"og-${snap.sha256.slice(0, 12)}"`,
      'Content-Length': snap.ogSvgBuf.length,
    });
    res.end(method === 'HEAD' ? undefined : snap.ogSvgBuf);
    return;
  }

  const notFoundBuf = Buffer.from(JSON.stringify({ error: 'Not Found' }), 'utf8');
  res.writeHead(404, {
    ...JSON_SECURITY_HEADERS,
    'Content-Length': notFoundBuf.length,
  });
  res.end(method === 'HEAD' ? undefined : notFoundBuf);
});

server.keepAliveTimeout = 65000;
server.headersTimeout = 66000;

server.listen(PORT, HOST, () => {
  console.log(`Buffalo Bills — Road to Super Bowl LXI listening on http://${HOST}:${PORT}`);
  if (UPSTREAM_INDEX_URL) {
    setTimeout(() => { maybeRefresh(true); }, 250).unref();
  }
});

let shuttingDown = false;
function gracefulShutdown(signal) {
  if (shuttingDown) return;
  shuttingDown = true;
  console.log(`Received ${signal}, shutting down cleanly...`);
  server.close(() => {
    process.exit(0);
  });
  setTimeout(() => {
    process.exit(0);
  }, 5000).unref();
}

process.on('SIGTERM', () => gracefulShutdown('SIGTERM'));
process.on('SIGINT', () => gracefulShutdown('SIGINT'));
