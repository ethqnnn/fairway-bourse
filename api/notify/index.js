// Form alerts. A Vercel function: POST /api/notify/ with {form, row}.
//
// The browser saves every form to Supabase first. Once that works, it calls this function, which
// emails a copy to the right @fairwaybourse.com address through Resend. The recipients are fixed
// here, so a visitor can never choose who gets mailed. Needs RESEND_API_KEY in Vercel
// (Production). Without it the function does nothing and the form still works.

const { confirmation } = require('./_confirm');

const { fromOurSite, isJson, clientIp, limiter, readBody, send } = require('../_guard');

const FROM = process.env.ALERT_FROM || 'Fairway Bourse <alerts@fairwaybourse.com>';
const limited = limiter({ perIp: 6, total: 120, windowMs: 10 * 60 * 1000 });
const confirmLimited = limiter({ perIp: 3, total: 40, windowMs: 60 * 60 * 1000 });
const confirmed = new Map(); // email -> time of the last confirmation, so the forms can't be used to flood someone's inbox
const CONFIRM_GAP_MS = 24 * 60 * 60 * 1000;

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
    const to = topic === 'data' ? TO.data : topic === 'broker' || topic === 'selling' ? TO.brokers : TO.support;
    const lead = topic === 'selling' && /^Seller lead/.test(String(row.message || ''));
    return { to, subject: lead ? `Seller lead: ${clean(row.name, 60) || 'no name'}` : `Contact form (${topic}): ${clean(row.name, 60) || 'no name'}` };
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
  if (req.method === 'GET') return send(res, 200, { ok: true });
  if (req.method !== 'POST') return send(res, 405, { error: 'method' });
  if (!fromOurSite(req) || !isJson(req)) return send(res, 403, { error: 'origin' });
  if (!process.env.RESEND_API_KEY) return send(res, 200, { ok: false, error: 'not_configured' });

  const ip = clientIp(req);
  if (limited(ip)) return send(res, 429, { error: 'rate' });

  let body;
  try { body = await readBody(req, 20000); } catch { return send(res, 400, { error: 'body' }); }
  const form = String(body.form || '');
  const row = body.row && typeof body.row === 'object' && !Array.isArray(body.row) ? body.row : null;
  if (!Object.prototype.hasOwnProperty.call(FORMS, form) || !row) return send(res, 400, { error: 'form' });

  const { to, subject } = FORMS[form](row);
  const replyTo = clean(row.email, 200);
  const payload = { from: FROM, to: [to], subject: subject.slice(0, 150), text: emailText(form, row) };
  const validEmail = /^[^@\s<>,;"']+@[^@\s<>,;"']+\.[^@\s<>,;"']{2,}$/.test(replyTo);
  if (validEmail) payload.reply_to = replyTo;

  const resend = body => fetch('https://api.resend.com/emails', {
    method: 'POST',
    headers: { 'content-type': 'application/json', authorization: `Bearer ${process.env.RESEND_API_KEY}` },
    body: JSON.stringify(body),
  });

  let teamOk = false, confirmOk = null;
  try { teamOk = (await resend(payload)).ok; } catch { teamOk = false; }

  // a branded confirmation to the person, from the address that will handle their reply.
  // It holds only fixed wording from our own lookup, at most one per address a day.
  const key = replyTo.toLowerCase();
  const last = confirmed.get(key) || 0;
  if (validEmail && Date.now() - last > CONFIRM_GAP_MS && !confirmLimited(ip)) {
    const lang = String((body.meta && body.meta.lang) || row.lang || 'en');
    const mail = confirmation(form, row, { lang });
    if (mail) {
      confirmed.set(key, Date.now());
      if (confirmed.size > 5000) confirmed.clear();
      try {
        confirmOk = (await resend({ from: `Fairway Bourse <${to}>`, to: [replyTo], reply_to: to, subject: mail.subject, html: mail.html, text: mail.text })).ok;
      } catch { confirmOk = false; }
    }
  }
  return send(res, teamOk ? 200 : 502, { ok: teamOk, confirmation: confirmOk });
};
