'use strict';

const http = require('http');
const fs = require('fs');
const path = require('path');
const zlib = require('zlib');

const PORT = Number(process.env.PORT) || 8080;
const HOST = process.env.K_SERVICE ? '0.0.0.0' : '127.0.0.1';
const INDEX_PATH = path.join(__dirname, 'index.html');

const SECURITY_HEADERS = Object.freeze({
  'Content-Security-Policy':
    "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self' data: https://i.ytimg.com; font-src 'self' data:; frame-src https://www.youtube-nocookie.com https://www.youtube.com; connect-src 'none'; frame-ancestors 'self';",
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

function extractSentinelJson(htmlText, startMarker, endMarker, varName) {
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

function buildStatusPayload(htmlText) {
  const fallback = {
    status: 'ok',
    app: 'bills-road-to-superbowl',
    lastSyncedUtc: null,
    bills: null,
    nextGame: null,
  };
  try {
    const data = extractSentinelJson(
      htmlText,
      '/* AUTO_UPDATE:BILLS_DATA_START */',
      '/* AUTO_UPDATE:BILLS_DATA_END */',
      'window.__BILLS_DATA__'
    );
    const sim = extractSentinelJson(
      htmlText,
      '/* AUTO_UPDATE:SIM_VERIFIED_START */',
      '/* AUTO_UPDATE:SIM_VERIFIED_END */',
      'window.__BILLS_SIM_VERIFIED__'
    );
    const s26 = data && data.season2026 ? data.season2026 : {};
    const bs = sim && sim.billsSummary ? sim.billsSummary : {};
    const cs = bs && bs.clinchStatus ? bs.clinchStatus : {};
    const ng = data && data.nextGame ? data.nextGame : null;
    const cal = sim && sim.calibration && sim.calibration.leaveOneOutMetrics
      ? sim.calibration.leaveOneOutMetrics
      : null;

    return {
      status: 'ok',
      app: 'bills-road-to-superbowl',
      season: s26.season || 2026,
      seasonPhase: s26.seasonPhase || 'REGULAR',
      currentWeek: s26.currentWeek || null,
      completedRegSeasonGames: s26.completedRegSeasonGames ?? null,
      remainingRegSeasonGames: s26.remainingRegSeasonGames ?? null,
      lastSyncedUtc: data?.lastSyncedUtc || sim?.meta?.generatedAtUTC || null,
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
      calibration: cal
        ? {
            brierScore: cal.brierScore ?? null,
            gamesEvaluated: cal.gamesEvaluated ?? null,
          }
        : null,
    };
  } catch (err) {
    console.warn('Status metadata extraction warning:', err.message);
    return fallback;
  }
}

// Pre-load & gzip-cache index.html and static API payloads once on startup (zero external calls)
const indexBuf = fs.readFileSync(INDEX_PATH);
const indexGzipBuf = zlib.gzipSync(indexBuf, { level: zlib.constants.Z_BEST_COMPRESSION });
const indexHtmlText = indexBuf.toString('utf8');
const statusPayloadBuf = Buffer.from(JSON.stringify(buildStatusPayload(indexHtmlText)), 'utf8');
const healthPayloadBuf = Buffer.from(JSON.stringify({ status: 'ok' }), 'utf8');

function acceptsGzip(req) {
  const enc = req.headers['accept-encoding'];
  return typeof enc === 'string' && /\bgzip\b/i.test(enc);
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
    res.writeHead(200, {
      ...JSON_SECURITY_HEADERS,
      'Content-Length': statusPayloadBuf.length,
    });
    res.end(method === 'HEAD' ? undefined : statusPayloadBuf);
    return;
  }

  if (pathname === '/' || pathname === '/index.html') {
    const useGzip = acceptsGzip(req);
    const body = useGzip ? indexGzipBuf : indexBuf;
    const headers = {
      ...SECURITY_HEADERS,
      'Content-Type': 'text/html; charset=utf-8',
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

  if (pathname === '/favicon.ico') {
    res.writeHead(204, { 'Cache-Control': 'public, max-age=86400' });
    res.end();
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
  console.log(`Buffalo Bills FIELD OS listening on http://localhost:${PORT}`);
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
