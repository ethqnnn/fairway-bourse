// Shared checks for the two site functions (/api/chat/ and /api/notify/).
// Files starting with an underscore are not routes, so this can't be called on its own.

const ALLOWED_HOSTS = ['fairwaybourse.com', 'www.fairwaybourse.com', 'fairway-bourse.vercel.app', 'localhost'];

const hostOk = host => ALLOWED_HOSTS.includes(host) || /^fairway-bourse(-[a-z0-9-]+)?\.vercel\.app$/.test(host);

// Browsers always send Origin on a POST. A request without one, or from another site, is a script, not our page.
function fromOurSite(req) {
  const site = req.headers['sec-fetch-site'];
  if (site && site !== 'same-origin') return false;
  const o = req.headers.origin;
  if (!o) return false;
  try { return hostOk(new URL(o).hostname); } catch { return false; }
}

function isJson(req) {
  return String(req.headers['content-type'] || '').toLowerCase().startsWith('application/json');
}

// Vercel sets these from the real connection, so a visitor can't fake them.
function clientIp(req) {
  return String(req.headers['x-real-ip'] || req.headers['x-vercel-forwarded-for'] || req.headers['x-forwarded-for'] || '')
    .split(',')[0].trim() || 'unknown';
}

// A per-visitor limit plus a ceiling for everyone together. It lives in memory on each server
// instance, so it is a brake, not a wall: the Vercel Firewall rule is the wall.
function limiter({ perIp, total, windowMs }) {
  const hits = new Map();
  let all = [];
  return ip => {
    const now = Date.now();
    all = all.filter(t => now - t < windowMs);
    if (all.length >= total) return true;
    const list = (hits.get(ip) || []).filter(t => now - t < windowMs);
    if (list.length >= perIp) return true;
    list.push(now);
    all.push(now);
    hits.set(ip, list);
    if (hits.size > 5000) hits.clear();
    return false;
  };
}

async function readBody(req, max) {
  if (req.body && typeof req.body === 'object' && !Buffer.isBuffer(req.body)) {
    if (JSON.stringify(req.body).length > max) throw new Error('too large');
    return req.body;
  }
  if (typeof req.body === 'string' || Buffer.isBuffer(req.body)) {
    const raw = String(req.body);
    if (raw.length > max) throw new Error('too large');
    return JSON.parse(raw || '{}');
  }
  let raw = '';
  for await (const chunk of req) { raw += chunk; if (raw.length > max) throw new Error('too large'); }
  const body = JSON.parse(raw || '{}');
  if (!body || typeof body !== 'object' || Array.isArray(body)) throw new Error('shape');
  return body;
}

const send = (res, status, body) => {
  res.statusCode = status;
  res.setHeader('Content-Type', 'application/json; charset=utf-8');
  res.setHeader('Cache-Control', 'no-store');
  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.end(JSON.stringify(body));
};

module.exports = { fromOurSite, isJson, clientIp, limiter, readBody, send };
