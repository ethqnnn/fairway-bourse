// Form alerts. A Vercel function: POST /api/notify/ with {form, row}.
//
// The browser saves every form to Supabase first. Once that works, it calls this function, which
// emails a copy to the right @fairwaybourse.com address through Resend. The recipients are fixed
// here, so a visitor can never choose who gets mailed. Needs RESEND_API_KEY in Vercel
// (Production). Without it the function does nothing and the form still works.

const FROM = process.env.ALERT_FROM || 'Fairway Bourse <alerts@fairwaybourse.com>';
const ALLOWED_HOSTS = ['fairwaybourse.com', 'www.fairwaybourse.com', 'fairway-bourse.vercel.app', 'localhost'];
const LIMIT = 8;                 // alerts per visitor per window, per server instance
const WINDOW_MS = 10 * 60 * 1000;
const hits = new Map();

const TO = {
  support: 'support@fairwaybourse.com',
  prices: 'prices@fairwaybourse.com',
  data: 'data@fairwaybourse.com',
  brokers: 'brokers@fairwaybourse.com',
};

// Which address gets each form, and the subject line.
const FORMS = {
  contact_messages: row => {
    const topic = clean(row.topic, 40) || 'general';
    const to = topic === 'data' ? TO.data : topic === 'broker' ? TO.brokers : TO.support;
    return { to, subject: `Contact form (${topic}): ${clean(row.name, 60) || 'no name'}` };
  },
  sale_reports: row => ({ to: TO.prices, subject: `Sale reported: ${clean(row.club_id, 40) || 'club not given'}, ${clean(row.price, 20) || 'no price'}` }),
  broker_claims: row => ({ to: TO.brokers, subject: `Broker profile claim: ${clean(row.firm, 80) || clean(row.name, 60) || 'no name'}` }),
  owner_signups: row => ({ to: TO.prices, subject: `Price alert sign-up: ${clean(row.club, 40) || 'club not given'}` }),
};

// Field labels, in the order they appear in the email. Anything else sent is ignored.
const FIELDS = [
  ['topic', 'Topic'], ['name', 'Name'], ['firm', 'Firm'], ['role', 'Role'], ['email', 'Email'], ['phone', 'Phone or WhatsApp'],
  ['club', 'Club'], ['club_id', 'Club'], ['class', 'Membership'], ['class_uid', 'Membership'], ['clubs', 'Clubs'],
  ['price', 'Price'], ['sold_month', 'Month sold'], ['includes_transfer_fee', 'Includes transfer fee'], ['intent', 'Interested in'],
  ['message', 'Message'], ['lang', 'Site language'], ['page', 'Sent from page'],
];

function clean(v, max) {
  if (v === undefined || v === null) return '';
  if (Array.isArray(v)) v = v.join(', ');
  return String(v).replace(/[\r\n]+/g, ' ').trim().slice(0, max);
}

function allowedOrigin(req) {
  const o = req.headers.origin || req.headers.referer || '';
  if (!o) return true;
  try {
    const host = new URL(o).hostname;
    return ALLOWED_HOSTS.includes(host) || (host.startsWith('fairway-bourse') && host.endsWith('.vercel.app'));
  } catch { return false; }
}

function limited(ip) {
  const now = Date.now();
  const list = (hits.get(ip) || []).filter(t => now - t < WINDOW_MS);
  list.push(now);
  hits.set(ip, list);
  if (hits.size > 5000) hits.clear();
  return list.length > LIMIT;
}

async function readBody(req) {
  if (req.body && typeof req.body === 'object') return req.body;
  if (typeof req.body === 'string') return JSON.parse(req.body || '{}');
  let raw = '';
  for await (const chunk of req) { raw += chunk; if (raw.length > 20000) throw new Error('too large'); }
  return JSON.parse(raw || '{}');
}

const send = (res, status, body) => {
  res.statusCode = status;
  res.setHeader('Content-Type', 'application/json; charset=utf-8');
  res.setHeader('Cache-Control', 'no-store');
  res.end(JSON.stringify(body));
};

function emailText(form, row) {
  const lines = [];
  const seen = new Set();
  for (const [key, label] of FIELDS) {
    const max = key === 'message' ? 4000 : 300;
    const value = key === 'message' ? String(row.message || '').trim().slice(0, max) : clean(row[key], max);
    if (!value || seen.has(label + value)) continue;
    seen.add(label + value);
    lines.push(key === 'message' ? `\n${label}:\n${value}\n` : `${label}: ${value}`);
  }
  lines.push('', `Form: ${form}`, `Received: ${new Date().toISOString()}`, 'Saved in Supabase as well. Reply to this email to answer the sender directly.');
  return lines.join('\n');
}

module.exports = async (req, res) => {
  if (req.method === 'GET') return send(res, 200, { ok: true, configured: Boolean(process.env.RESEND_API_KEY) });
  if (req.method !== 'POST') return send(res, 405, { error: 'method' });
  if (!allowedOrigin(req)) return send(res, 403, { error: 'origin' });
  if (!process.env.RESEND_API_KEY) return send(res, 200, { ok: false, error: 'not_configured' });

  const ip = String(req.headers['x-forwarded-for'] || '').split(',')[0].trim() || 'unknown';
  if (limited(ip)) return send(res, 429, { error: 'rate' });

  let body;
  try { body = await readBody(req); } catch { return send(res, 400, { error: 'body' }); }
  const form = String(body.form || '');
  const row = body.row && typeof body.row === 'object' ? body.row : null;
  if (!FORMS[form] || !row) return send(res, 400, { error: 'form' });

  const { to, subject } = FORMS[form](row);
  const replyTo = clean(row.email, 200);
  const payload = { from: FROM, to: [to], subject: subject.slice(0, 150), text: emailText(form, row) };
  if (/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(replyTo)) payload.reply_to = replyTo;

  try {
    const r = await fetch('https://api.resend.com/emails', {
      method: 'POST',
      headers: { 'content-type': 'application/json', authorization: `Bearer ${process.env.RESEND_API_KEY}` },
      body: JSON.stringify(payload),
    });
    if (!r.ok) return send(res, 502, { error: 'upstream', status: r.status });
    return send(res, 200, { ok: true });
  } catch {
    return send(res, 502, { error: 'upstream' });
  }
};
