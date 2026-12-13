{
  const CFG = (() => { try { return JSON.parse(document.getElementById('fi-config').textContent); } catch (e) { return {}; } })();
  const STR = CFG.i18n || {};
  // T('English text', {name: value}) returns the page language's version
  const T = (s, vars) => (STR[s] || s).replace(/\{(\w+)\}/g, (m, k) => (vars && k in vars ? vars[k] : m));
  window.fbT = T;

  // header: light/dark switch and the phone menu
  const root = document.documentElement;
  const themeBtns = document.querySelectorAll('.theme-btn');
  const isDark = () => root.dataset.theme ? root.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
  const labelTheme = () => themeBtns.forEach(b => {
    if (b.getAttribute('role') === 'switch') b.setAttribute('aria-checked', String(isDark()));
    else b.setAttribute('aria-label', isDark() ? T('Switch to light mode') : T('Switch to dark mode'));
  });
  labelTheme();
  themeBtns.forEach(b => b.addEventListener('click', () => {
    root.dataset.theme = isDark() ? 'light' : 'dark';
    try { localStorage.setItem('fb-theme', root.dataset.theme); } catch (e) {}
    labelTheme();
    window.dispatchEvent(new Event('fb-theme'));
  }));

  // phone: the More sheet and the Ask tab
  const sheet = document.getElementById('more-sheet'), backdrop = document.querySelector('[data-sheet-backdrop]');
  const moreBtn = document.querySelector('[data-open-more]');
  const setSheet = open => {
    if (!sheet) return;
    sheet.hidden = !open; backdrop.hidden = !open;
    moreBtn.setAttribute('aria-expanded', String(open));
    document.documentElement.style.overflow = open ? 'hidden' : '';
    if (open) (sheet.querySelector('a,button') || sheet).focus(); else moreBtn.focus();
  };
  if (moreBtn) {
    moreBtn.addEventListener('click', () => setSheet(sheet.hidden));
    backdrop.addEventListener('click', () => setSheet(false));
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && sheet && !sheet.hidden) setSheet(false); });
    sheet.addEventListener('click', e => { if (e.target.closest('[data-cur]')) setTimeout(() => setSheet(false), 150); });
  }
  const askTab = document.querySelector('[data-open-chat]');
  if (askTab) askTab.addEventListener('click', () => { const l = document.querySelector('.chat-launch'); if (l) l.click(); });

  // phone: long sections start folded so the page reads like an app, not a printout
  if (matchMedia('(max-width: 760px)').matches) {
    document.querySelectorAll('[data-fold]').forEach(d => { let keep = false; try { keep = !!(location.hash && d.querySelector(location.hash)); } catch (e) { keep = false; } if (!keep) d.open = false; });
  }
  const navEl = document.querySelector('.nav'), menuBtn = document.querySelector('.menu-btn');
  if (navEl && menuBtn) {
    const setMenu = open => { navEl.classList.toggle('open', open); menuBtn.setAttribute('aria-expanded', String(open)); menuBtn.textContent = open ? T('Close') : T('Menu'); };
    menuBtn.addEventListener('click', () => setMenu(!navEl.classList.contains('open')));
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && navEl.classList.contains('open')) { setMenu(false); menuBtn.focus(); } });
    navEl.querySelectorAll('nav a').forEach(a => a.addEventListener('click', () => setMenu(false)));
  }
  // wide screens: keep the header on one row, dropping the least used links first, then stacking it neatly
  const fitNav = () => {
    if (!navEl) return;
    navEl.classList.remove('nav-t1', 'nav-t2', 'nav-t3');
    if (innerWidth <= 760) return;
    const oneRow = () => navEl.getBoundingClientRect().height <= 84;
    for (const c of ['nav-t1', 'nav-t2', 'nav-t3']) { if (oneRow()) break; navEl.classList.add(c); }
  };
  fitNav();
  let navRaf = 0;
  addEventListener('resize', () => { cancelAnimationFrame(navRaf); navRaf = requestAnimationFrame(fitNav); });
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(fitNav);
  window.fbFitNav = fitNav;
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const FX = CFG.fx || { rates: { SGD: 1 } };
  const LOCALE = CFG.intl || 'en-SG';
  // every price is written in its club's own currency; LOCAL keeps it that way, any other choice converts
  const LOCAL = 'LOCAL';
  const SYM = { SGD: 'S$', MYR: 'RM', PHP: '₱', THB: '฿', IDR: 'Rp', VND: '₫' };
  const CODE = { 'S$': 'SGD', RM: 'MYR', '₱': 'PHP', '฿': 'THB', Rp: 'IDR', '₫': 'VND' };
  let CUR = LOCAL;
  try { CUR = localStorage.getItem('fb-cur-picked') || FX.default || LOCAL; } catch (e) { CUR = FX.default || LOCAL; }
  if (CUR !== LOCAL && !FX.rates[CUR]) CUR = LOCAL;
  const native = from => CUR === LOCAL || CUR === from || !FX.rates[from];
  // amount in the chosen currency, split into symbol and number so the symbol can be set small
  const moneyParts = (n, from = 'SGD', compactAt = 1e7) => {
    if (native(from)) return { cur: SYM[from] || from + ' ', amt: Math.round(n).toLocaleString('en-SG') };
    const v = n / FX.rates[from] * FX.rates[CUR];
    const big = v >= compactAt;
    const nf = new Intl.NumberFormat(LOCALE, { style: 'currency', currency: CUR, currencyDisplay: 'narrowSymbol',
      notation: big ? 'compact' : 'standard', maximumFractionDigits: big ? 1 : 0, minimumFractionDigits: 0 });
    const parts = nf.formatToParts(v);
    return { cur: parts.filter(x => x.type === 'currency').map(x => x.value).join('').trim() || CUR,
             amt: parts.filter(x => x.type !== 'currency' && x.type !== 'literal' || (x.type === 'literal' && x.value.trim())).map(x => x.value).join('').trim() };
  };
  const fmt = (n, from = 'SGD') => { if (n == null) return '–'; const p = moneyParts(n, from); return (native(from) ? '' : '≈') + p.cur + p.amt; };
  const orig = (n, from) => (SYM[from] || from + ' ') + Math.round(n).toLocaleString('en-SG');
  const fmtMonth = s => new Intl.DateTimeFormat(LOCALE, { year: 'numeric', month: 'short' }).format(new Date(s + 'T00:00:00'));

  // ---- currency display: figures written in their local currency are repainted in the chosen one ----
  const FIG = /(?<![A-Za-z])(S\$|RM|₱|฿|Rp|₫)\s?(\d(?:[\d,]*\d)?(?:\.\d+)?)([km](?![a-z]))?/g;
  const HAS_FIG = /(?<![A-Za-z])(S\$|RM|₱|฿|Rp|₫)\s?\d/;
  const SKIP = 'script,style,textarea,input,select,code,svg,.money,.fx,.prefs,[data-fx-note]';
  function paintMoney(el) {
    const n = Number(el.dataset.v), from = el.dataset.c || 'SGD';
    const p = el.dataset.k && native(from) && n >= 1e7 ? { cur: SYM[from] || from + ' ', amt: (n / 1e6).toFixed(1).replace(/\.0$/, '') + 'm' } : moneyParts(n, from, el.dataset.k ? 1e6 : 1e7);
    const c = el.querySelector('.cur'), a = el.querySelector('.amt');
    if (c) c.textContent = (native(from) ? '' : '≈') + p.cur;
    if (a) a.textContent = p.amt;
    el.title = native(from) ? '' : orig(n, from);
    const big = el.closest('.ask-fig,.tool-fig');
    if (big) fitFig(big);
  }
  // shrink a headline figure until it fits its column, so long peso or rupiah amounts never spill
  function fitFig(el) {
    el.style.fontSize = '';
    if (!el.clientWidth) return;
    let fs = parseFloat(getComputedStyle(el).fontSize);
    while (el.scrollWidth > el.clientWidth + 1 && fs > 22) { fs -= 2; el.style.fontSize = fs + 'px'; }
  }
  let fitTimer;
  window.addEventListener('resize', () => { clearTimeout(fitTimer); fitTimer = setTimeout(() => document.querySelectorAll('.ask-fig,.tool-fig').forEach(fitFig), 120); });
  function paintFx(el) {
    const n = Number(el.dataset.v), from = el.dataset.c || 'SGD';
    el.textContent = native(from) ? el.dataset.orig : fmt(n, from);
    el.title = native(from) ? '' : el.dataset.orig;
  }
  function wrapFigures(rootEl) {
    if (!rootEl) return rootEl;
    const walker = document.createTreeWalker(rootEl, NodeFilter.SHOW_TEXT, {
      acceptNode: n => (n.parentElement && !n.parentElement.closest(SKIP) && HAS_FIG.test(n.nodeValue) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT),
    });
    const nodes = [];
    while (walker.nextNode()) nodes.push(walker.currentNode);
    for (const node of nodes) {
      const text = node.nodeValue, frag = document.createDocumentFragment();
      let last = 0;
      FIG.lastIndex = 0;
      for (const m of text.matchAll(FIG)) {
        frag.append(text.slice(last, m.index));
        const span = document.createElement('span');
        span.className = 'fx';
        span.dataset.orig = m[0];
        span.dataset.c = CODE[m[1]] || 'SGD';
        span.dataset.v = Number(m[2].replace(/,/g, '')) * ({ k: 1e3, m: 1e6 }[m[3]] || 1);
        paintFx(span);
        frag.append(span);
        last = m.index + m[0].length;
      }
      frag.append(text.slice(last));
      node.replaceWith(frag);
    }
    return rootEl;
  }
  window.fbWrap = wrapFigures;
  function applyCurrency(code, announce = true) {
    CUR = code === LOCAL || FX.rates[code] ? code : LOCAL;
    if (announce) { try { localStorage.setItem('fb-cur-picked', CUR); } catch (e) { /* private mode */ } }
    document.querySelectorAll('.money[data-v]').forEach(paintMoney);
    document.querySelectorAll('.fx[data-v]').forEach(paintFx);
    document.querySelectorAll('[data-cur-label]').forEach(el => { el.textContent = CUR === LOCAL ? T('Local') : CUR; });
    if (window.fbFitNav) window.fbFitNav();
    document.querySelectorAll('.prefs-curs [data-cur]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.cur === CUR)));
    const note = document.querySelector('[data-fx-note]');
    if (note) {
      const converted = [...document.querySelectorAll('main .money[data-c], main .fx[data-c]')].some(el => !native(el.dataset.c));
      note.hidden = CUR === LOCAL || !converted;
      const d = FX.date ? new Intl.DateTimeFormat(LOCALE, { year: 'numeric', month: 'short', day: 'numeric' }).format(new Date(FX.date + 'T00:00:00')) : '';
      note.querySelector('[data-fx-text]').textContent = T("Showing prices in {cur}, converted at this week's rates ({date}). Each membership is bought and sold in its own country's currency.", { cur: CUR, date: d });
    }
    if (announce) window.dispatchEvent(new Event('fb-cur'));
  }
  const prefs = document.querySelector('.prefs');
  document.addEventListener('click', e => {
    const b = e.target.closest('[data-cur]');
    if (b) { applyCurrency(b.dataset.cur); if (prefs) prefs.open = false; return; }
    if (prefs && prefs.open && !prefs.contains(e.target)) prefs.open = false;
  });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && prefs && prefs.open) { prefs.open = false; prefs.querySelector('summary').focus(); } });
  const pageLink = path => (CFG.preview ? CFG.base + path.replace(/^\//, '') + 'index.html' : path);
  const setMoney = (el, n, fallback, cur = 'SGD') => {
    el.textContent = '';
    if (n == null) { el.textContent = fallback || '–'; return; }
    const w = document.createElement('span'); w.className = 'money'; w.dataset.v = n; w.dataset.c = cur;
    const c = document.createElement('span'); c.className = 'cur';
    const a = document.createElement('span'); a.className = 'amt';
    w.append(c, a); el.append(w); paintMoney(w);
  };
  const dataEl = $('#market-data');
  const DATA = dataEl ? JSON.parse(dataEl.textContent) : null;
  const clubById = id => DATA && DATA.clubs.find(c => c.id === id);

  // label stacked table cells for narrow screens
  for (const t of $$('table.stack')) {
    const heads = [...t.rows[0].cells].map(c => c.textContent.trim());
    for (const row of [...t.tBodies[0].rows]) [...row.cells].forEach((c, i) => { c.dataset.l = heads[i] || ''; });
  }

  // fill a class <select> for the chosen club
  function fillClasses(select, club, keep) {
    select.textContent = '';
    for (const k of club.classes) {
      const o = document.createElement('option');
      o.value = k.uid; o.textContent = k.name;
      select.append(o);
    }
    if (keep && club.classes.some(k => k.uid === keep)) select.value = keep;
  }

  // valuation tool
  const tool = $('[data-tool]');
  if (tool && DATA) {
    const clubSel = $('#vt-club', tool), classSel = $('#vt-class', tool);
    const out = n => $(`[data-out="${n}"]`, tool);
    const update = () => {
      const club = clubById(clubSel.value);
      const k = club.classes.find(x => x.uid === classSel.value) || club.classes[0];
      const payer = ($('input[name="vt-fee"]:checked', tool) || {}).value || 'buyer';
      tool.style.setProperty('--club', getComputedStyle(document.body).getPropertyValue('--club'));
      const cur = club.currency || 'SGD', m = n => fmt(n, cur);
      const ref = !k.indicative && k.reference ? k.reference : null;
      const base = k.indicative || (ref && ref.price) || null;
      const label = tool.querySelector('.tool-label');
      if (label) label.textContent = ref ? T('Last reported price') : T('Indicative price');
      if (k.indicative) {
        setMoney(out('price'), k.indicative, null, cur);
        out('range').textContent = k.basis_line || '';
      } else if (ref) {
        setMoney(out('price'), ref.price, null, cur);
        out('range').textContent = ref.text || '';
      } else {
        out('price').textContent = T('No recent listing');
        out('range').textContent = k.last_seen ? T('Last seen asking {price} in {month}', { price: m(k.last_seen.price), month: fmtMonth(k.last_seen.posted) }) : '';
      }
      const fee = k.transfer_fee;
      out('fee').textContent = fee ? m(fee) : T('Ask the club');
      if (payer === 'buyer') {
        out('net-label').textContent = T('Buyer pays in total');
        out('net').textContent = base && fee ? m(base + fee) : (base ? T('{price} plus fee', { price: m(base) }) : '–');
      } else {
        out('net-label').textContent = T('Seller keeps');
        out('net').textContent = base && fee ? m(base - fee) : (base ? T('{price} less fee', { price: m(base) }) : '–');
      }
      out('years').textContent = club.has_lease ? T('{years} years', { years: club.years_left }) : T('No lease date');
      out('per-year').textContent = k.per_year ? m(k.per_year) : '–';
      const link = out('link');
      link.href = pageLink(club.url_path);
      link.textContent = T('See every {club} listing', { club: club.short });
      for (const h of $$('[data-bind="class_uid"]')) h.value = k.uid;
      wrapFigures(tool);
    };
    clubSel.addEventListener('change', () => { fillClasses(classSel, clubById(clubSel.value)); update(); });
    classSel.addEventListener('change', update);
    $$('input[name="vt-fee"]', tool).forEach(r => r.addEventListener('change', update));
    fillClasses(classSel, clubById(clubSel.value));
    update();
    window.addEventListener('fb-cur', update);
  }


  // club page: switch membership type like a size selector
  const clubDataEl = $('#club-data');
  if (clubDataEl) {
    const CD = JSON.parse(clubDataEl.textContent);
    const o = n => $(`[data-out="${n}"]`);
    const set = (n, v) => { const el = o(n); if (el) el.textContent = v; };
    const show = uid => {
      const k = CD.classes.find(x => x.uid === uid); if (!k) return;
      $$('.chip').forEach(c => c.setAttribute('aria-pressed', String(c.dataset.class === uid)));
      $$('[data-rosette]').forEach(r => { r.hidden = r.dataset.rosette !== uid; });
      set('class-name', k.name); set('uid', k.uid);
      const fig = o('ask'), cur = CD.currency || 'SGD';
      if (k.indicative) {
        set('ask-label', T('Indicative price')); setMoney(fig, k.indicative, null, cur); fig.classList.remove('quiet');
      } else if (k.reference) {
        set('ask-label', T('Last reported price')); setMoney(fig, k.reference.price, null, cur); fig.classList.remove('quiet');
      } else {
        set('ask-label', T('No listing in the last six months')); setMoney(fig, k.last_seen ? k.last_seen.price : null, null, cur); fig.classList.add('quiet');
      }
      const sub = o('ask-sub'); sub.textContent = '';
      const basis = document.createElement('span');
      basis.textContent = k.indicative ? (k.basis_line || '') : k.reference ? (k.reference.text || '')
        : (k.last_seen ? T('Last seen asking in {month}; too old to count', { month: fmtMonth(k.last_seen.posted) }) : T('No listing recorded yet'));
      sub.append(basis);
      if (k.vs_prior) {
        const pill = document.createElement('span');
        pill.className = 'pill ' + (k.vs_prior.pct > 0 ? 'pill-up' : 'pill-down');
        pill.textContent = k.vs_prior.text;
        sub.append(' ', pill);
      }
      const ls = o('last-sale');
      if (ls) { ls.textContent = k.last_sale_text || ''; ls.hidden = !k.last_sale_text; }
      set('fee', k.transfer_fee ? fmt(k.transfer_fee, cur) : T('Ask the club'));
      set('sub', k.subscription ? (SYM[cur] || cur + ' ') + k.subscription.toLocaleString('en-SG', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : T('Ask the club'));
      set('per-year', k.per_year ? fmt(k.per_year, cur) : '–');
      for (const h of $$('[data-bind="class_uid"]')) h.value = k.uid;
      wrapFigures(o('ask-sub')); wrapFigures(o('last-sale')); wrapFigures(o('fee')); wrapFigures(o('sub'));
    };
    $$('.chip').forEach(c => c.addEventListener('click', () => show(c.dataset.class)));
  }

  // report-a-sale class picker
  const rsClub = $('#rs-club'), rsClass = $('#rs-class');
  if (rsClub && rsClass && DATA) {
    let want = null;
    try { want = new URLSearchParams(location.search).get('club'); } catch (e) { /* no query in this frame */ }
    if (want && clubById(want)) rsClub.value = want;
    rsClub.addEventListener('change', () => fillClasses(rsClass, clubById(rsClub.value)));
    fillClasses(rsClass, clubById(rsClub.value));
  }

  // page-level class for the tracking form on club pages
  const pc = $('#page-class');
  if (pc) { const v = JSON.parse(pc.textContent).class_uid; for (const h of $$('[data-bind="class_uid"]')) if (!h.value) h.value = v; }

  // branded pop-up for form results
  const popup = ({ ok, title, body, note }) => {
    const prev = document.activeElement;
    const d = document.createElement('dialog');
    d.className = 'pop ' + (ok ? 'pop-ok' : 'pop-err');
    d.setAttribute('aria-labelledby', 'pop-title');
    const esc = x => String(x).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
    d.innerHTML = `<div class="pop-head"><span class="pop-badge" aria-hidden="true"><img src="/static/img/birdie.svg" alt="" width="64" height="64"><i>${ok
      ? '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3"><path d="M5 12.5l4.5 4.5L19 7.5" stroke-linecap="round" stroke-linejoin="round"/></svg>'
      : '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3"><path d="M12 7v6M12 17h.01" stroke-linecap="round"/></svg>'}</i></span></div>
      <div class="pop-body"><h2 id="pop-title">${esc(title)}</h2><p>${esc(body)}</p>${note ? `<p class="pop-note">${esc(note)}</p>` : ''}
      <button type="button" class="btn pop-btn">${esc(ok ? T('Done') : T('Try again'))}</button></div>`;
    document.body.append(d);
    const shut = () => { d.classList.add('closing'); setTimeout(() => { d.close(); d.remove(); if (prev && prev.focus) prev.focus(); }, 180); };
    d.querySelector('.pop-btn').addEventListener('click', shut);
    d.addEventListener('cancel', e => { e.preventDefault(); shut(); });
    d.addEventListener('click', e => { if (e.target === d) shut(); });
    if (d.showModal) d.showModal(); else d.setAttribute('open', '');
    d.querySelector('.pop-btn').focus();
  };
  const DONE = {
    owner_signups: ["You're tracking it", "We'll email you when the indicative price moves."],
    sale_reports: ['Thank you for reporting a sale', "We check it against the club's records before it goes into the index. Your name is never published."],
    broker_claims: ['Profile claim received', "We'll email you within two working days to verify your details."],
    contact_messages: ['Message sent', 'A person reads every message. We usually reply within two working days.'],
  };

  // forms: insert-only into Supabase when configured
  for (const form of $$('form[data-form]')) {
    form.addEventListener('submit', async ev => {
      ev.preventDefault();
      const msg = $('.form-msg', form);
      msg.className = 'form-msg';
      const invalid = [...form.elements].find(el => el.willValidate && !el.checkValidity());
      if (invalid) { msg.textContent = T('Please complete: {field}.', { field: invalid.dataset.name || ((form.querySelector(`label[for="${invalid.id}"]`) || {}).textContent || invalid.name).trim() }); msg.classList.add('err'); invalid.focus(); return; }
      const row = {};
      const fd = new FormData(form);
      for (const [k, v] of fd.entries()) {
        if (k === 'clubs') (row.clubs = row.clubs || []).push(v);
        else row[k] = v;
      }
      if (row.price) row.price = Number(row.price);
      if (form.dataset.compose === 'sell') {
        // the seller form saves as a contact message: fold its extra fields into the message text
        row.message = ['Seller lead', `Club: ${row.sell_club || ''}`, `Membership: ${row.sell_class || 'not given'}`,
          `Price in mind: ${row.sell_price || 'not given'}`, `Timing: ${row.sell_when || ''}`,
          `Agreed to be introduced to up to three brokers: ${row.consent === 'yes' ? 'yes' : 'no'}`].join('\n');
        for (const k of ['sell_club', 'sell_class', 'sell_price', 'sell_when', 'consent']) delete row[k];
      }
      row.page = location.pathname;
      if (!CFG.supabase_url || !CFG.supabase_anon_key) {
        msg.textContent = T('This preview is not connected to a database yet, so nothing was sent.');
        msg.classList.add('err');
        return;
      }
      const btn = $('button[type="submit"]', form);
      btn.disabled = true;
      try {
        const r = await fetch(`${CFG.supabase_url}/rest/v1/${form.dataset.form}`, {
          method: 'POST',
          headers: Object.assign({ 'Content-Type': 'application/json', apikey: CFG.supabase_anon_key, Prefer: 'return=minimal' }, CFG.supabase_anon_key.startsWith('sb_') ? {} : { Authorization: `Bearer ${CFG.supabase_anon_key}` }),
          body: JSON.stringify(row),
        });
        if (!r.ok) throw new Error(r.status);
        // email a copy to the team; the form has already been saved, so a failure here is ignored
        const labels = {};
        for (const sel of $$('select', form)) if (sel.name && sel.selectedIndex >= 0) labels[sel.name] = sel.options[sel.selectedIndex].text;
        for (const r of $$('input[type="radio"]:checked', form)) labels[r.name] = (r.closest('label') || {}).textContent || r.value;
        const meta = { lang: document.documentElement.lang || 'en', labels };
        if (form.dataset.form === 'owner_signups') {
          const vc = $('#vt-class'), cn = $('[data-out="class-name"]');
          meta.membership = vc && vc.selectedIndex >= 0 ? vc.options[vc.selectedIndex].text : cn ? cn.textContent : '';
        }
        fetch('/api/notify/', { method: 'POST', keepalive: true, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ form: form.dataset.form, row, meta }) }).catch(() => {});
        form.reset();
        msg.textContent = '';
        const [title, body] = form.dataset.doneTitle ? [form.dataset.doneTitle, form.dataset.doneBody || ''] : DONE[form.dataset.form] || ['Message sent', ''];
        popup({ ok: true, title: form.dataset.doneTitle ? title : T(title), body: form.dataset.doneTitle ? body : T(body), note: row.email ? T('A confirmation is on its way to {email}.', { email: row.email }) : '' });
      } catch (e) {
        msg.textContent = '';
        popup({ ok: false, title: T("That didn't go through"), body: T('Check your connection and try again. Nothing was saved.') });
      } finally { btn.disabled = false; }
    });
  }

  wrapFigures(document.querySelector('main'));
  applyCurrency(CUR, false);

  // price history chart: reported prices then today's ask
  for (const box of $$('.chart[data-chart]')) {
    const spec = JSON.parse(box.dataset.chart);
    const pts = spec.points.map(p => ({ ...p, t: new Date(p.date + 'T00:00:00').getTime() }));
    const svgNS = 'http://www.w3.org/2000/svg';
    const draw = () => {
      const W = box.clientWidth, H = box.clientHeight, narrow = W < 520;
      const m = { l: narrow ? 8 : 12, r: narrow ? 8 : 16, t: 34, b: 40 };
      const tMin = Math.min(...pts.map(p => p.t)), tMax = Math.max(...pts.map(p => p.t));
      const hiV = Math.max(...pts.map(p => p.price)), loV = Math.min(...pts.map(p => p.price));
      const pad = Math.max((hiV - loV) * .35, hiV * .04), vMax = hiV + pad, vMin = Math.max(0, loV - pad);
      const x = t => m.l + (W - m.l - m.r) * (tMax === tMin ? .5 : (t - tMin) / (tMax - tMin));
      const y = v => m.t + (H - m.t - m.b) * (1 - (v - vMin) / (vMax - vMin));
      const ink = getComputedStyle(box).getPropertyValue('--club-ink') || spec.ink;
      let s = `<line x1="${m.l}" x2="${W - m.r}" y1="${H - m.b + 6}" y2="${H - m.b + 6}" stroke="currentColor" stroke-opacity=".35"/>`;
      const line = pts.map(p => x(p.t) + ',' + y(p.price)).join(' ');
      s += `<polygon fill="${ink}" fill-opacity=".08" points="${x(pts[0].t)},${H - m.b + 6} ${line} ${x(pts[pts.length - 1].t)},${H - m.b + 6}"/>`;
      s += `<polyline fill="none" stroke="${ink}" stroke-width="1.75" stroke-linejoin="round" points="${line}"/>`;
      const many = pts.length > 5;
      const short = v => { const c = spec.currency || 'SGD'; return native(c) && v >= 1e7 ? (SYM[c] || c + ' ') + (v / 1e6).toFixed(1).replace(/\.0$/, '') + 'm' : fmt(v, c); };
      const peak = pts.reduce((a, p, i) => (p.price > pts[a].price ? i : a), 0);
      const last = pts.length - 1;
      const peakClear = peak !== 0 && peak !== last && Math.abs(x(pts[peak].t) - x(pts[last].t)) > 120 && Math.abs(x(pts[peak].t) - x(pts[0].t)) > 120;
      const labelled = new Set(many ? [0, last].concat(peakClear ? [peak] : []) : pts.map((_, i) => i));
      pts.forEach((p, i) => {
        const cx = x(p.t), cy = y(p.price), anchor = i === 0 ? 'start' : i === pts.length - 1 ? 'end' : 'middle';
        const now = p.kind === 'Now', sold = p.kind === 'Sold';
        if (!many || now || sold) {
          s += `<circle cx="${cx}" cy="${cy}" r="${now ? 6 : 4.5}" fill="${now || sold ? ink : 'var(--cert)'}" stroke="${ink}" stroke-width="2"/>`;
        }
        if (labelled.has(i)) {
          const above = !(many && i === peak && cy < m.t + 10);
          s += `<text x="${cx}" y="${above ? cy - 14 : cy + 24}" text-anchor="${anchor}" font-size="${narrow ? 14 : 16}" style="font-family:var(--sans)" font-weight="600" fill="currentColor">${short(p.price)}</text>`;
        }
        if (!many) {
          s += `<text x="${cx}" y="${H - 14}" text-anchor="${anchor}" font-size="13" fill="currentColor" fill-opacity=".65">${fmtMonth(p.date)}${narrow ? '' : ', ' + p.kind.toLowerCase()}</text>`;
        }
      });
      if (many) {  // year ticks instead of a date under every point
        const y0 = new Date(tMin).getFullYear(), y1 = new Date(tMax).getFullYear();
        const step = Math.max(1, Math.ceil((y1 - y0) / (narrow ? 4 : 7) / 5) * 5);
        for (let yr = Math.ceil(y0 / step) * step; yr <= y1; yr += step) {
          const tx = x(new Date(yr + '-01-01T00:00:00').getTime());
          if (tx < m.l + 44 || tx > W - m.r - 44) continue;
          s += `<text x="${tx}" y="${H - 14}" text-anchor="middle" font-size="13" fill="currentColor" fill-opacity=".65">${yr}</text>`;
        }
        s += `<text x="${m.l}" y="${H - 14}" font-size="13" fill="currentColor" fill-opacity=".65">${y0}</text>`;
        s += `<text x="${W - m.r}" y="${H - 14}" text-anchor="end" font-size="13" fill="currentColor" fill-opacity=".65">${pts[last].kind === 'Now' ? T('Now') : new Date(tMax).getFullYear()}</text>`;
      }
      let svg = box.querySelector('svg');
      if (!svg) { svg = document.createElementNS(svgNS, 'svg'); box.append(svg); }
      svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
      svg.innerHTML = s;
    };
    const ro = new ResizeObserver(draw);
    ro.observe(box);
    window.addEventListener('fb-theme', draw);
    window.addEventListener('fb-cur', draw);
  }
}

// contact form: a link like /contact/?topic=data picks the topic for the reader
{
  const topic = new URLSearchParams(location.search).get('topic');
  const sel = document.querySelector('select[name="topic"]');
  if (topic && sel && [...sel.options].some(o => o.value === topic)) sel.value = topic;
}

// club finder: filter, sort and search the price register without reloading
{
  const T = window.fbT || (x => x);
  document.querySelectorAll('[data-explorer]').forEach(ex => {
    const rows = [...ex.querySelectorAll('.board-ex .board-row')];
    if (!rows.length) return;
    const body = rows[0].parentElement;
    const limit = Number(ex.dataset.limit) || 0;
    const fixed = ex.dataset.fixed || '';
    const $ = sel => ex.querySelector(sel);
    const q = $('[data-ex-q]'), budget = $('[data-ex-budget]'), type = $('[data-ex-type]'), sort = $('[data-ex-sort]'), live = $('[data-ex-live]');
    const chips = [...ex.querySelectorAll('[data-ex-country]')];
    const count = $('[data-ex-count]'), empty = $('[data-ex-empty]'), all = $('[data-ex-all]');
    let country = '', expanded = !limit;
    const ORDER = {
      featured: (a, b) => b.dataset.live - a.dataset.live || b.dataset.v - a.dataset.v,
      high: (a, b) => b.dataset.v - a.dataset.v,
      low: (a, b) => (Number(a.dataset.v) || Infinity) - (Number(b.dataset.v) || Infinity),
      listings: (a, b) => b.dataset.n - a.dataset.n || b.dataset.v - a.dataset.v,
      name: (a, b) => a.dataset.name.localeCompare(b.dataset.name),
      lease: (a, b) => b.dataset.years - a.dataset.years || b.dataset.v - a.dataset.v,
    };
    // filters are kept in the address so a filtered view can be shared or bookmarked
    const params = new URLSearchParams(location.search);
    const setIf = (el, v) => { if (el && v != null && [...(el.options || [])].some(o => o.value === v)) el.value = v; };
    if (!fixed && params.get('country')) country = params.get('country');
    setIf(budget, params.get('budget')); setIf(type, params.get('type')); setIf(sort, params.get('sort'));
    if (live && params.get('live') === '1') live.checked = true;
    if (q && params.get('q')) q.value = params.get('q');
    const filtering = () => !!(country || (q && q.value.trim()) || (budget && budget.value) || (type && type.value) || (live && live.checked));
    function apply(save) {
      const term = q ? q.value.trim().toLowerCase() : '';
      const [lo, hi] = budget && budget.value ? budget.value.split('-').map(Number) : [0, Infinity];
      const list = rows.filter(r =>
        (!country || r.dataset.country === country) &&
        (!term || r.dataset.q.includes(term)) &&
        (!type || !type.value || r.dataset.types.split(' ').includes(type.value)) &&
        (!live || !live.checked || r.dataset.live === '1') &&
        (!budget || !budget.value || (Number(r.dataset.v) >= lo && Number(r.dataset.v) < hi)));
      list.sort(ORDER[sort ? sort.value : 'featured'] || ORDER.featured);
      const shown = expanded ? list : list.slice(0, limit);
      rows.forEach(r => { r.hidden = true; });
      list.forEach(r => body.appendChild(r));
      shown.forEach(r => { r.hidden = false; });
      chips.forEach(c => {
        c.setAttribute('aria-pressed', String(c.dataset.exCountry === country));
        if (c.dataset.exCountry === country && c.parentElement.scrollWidth > c.parentElement.clientWidth) c.parentElement.scrollLeft = c.offsetLeft - c.parentElement.offsetLeft - 8;
      });
      count.textContent = shown.length < list.length ? T('Showing {shown} of {total} clubs', { shown: shown.length, total: list.length })
        : list.length === 1 ? T('Showing {total} club', { total: 1 }) : T('Showing {total} clubs', { total: list.length });
      empty.hidden = list.length > 0;
      if (all) { all.parentElement.hidden = shown.length >= list.length; all.hidden = false; all.textContent = T('Show all {count} clubs', { count: list.length }); }
      if (save && !fixed) {
        const p = new URLSearchParams(location.search);
        const put = (k, v) => (v ? p.set(k, v) : p.delete(k));
        put('country', country); put('q', q && q.value.trim()); put('budget', budget && budget.value);
        put('type', type && type.value); put('sort', sort && sort.value !== 'featured' ? sort.value : ''); put('live', live && live.checked ? '1' : '');
        const qs = p.toString();
        history.replaceState(null, '', location.pathname + (qs ? '?' + qs : '') + location.hash);
      }
    }
    chips.forEach(c => c.addEventListener('click', () => { country = c.dataset.exCountry; apply(true); }));
    [budget, type, sort, live].forEach(el => el && el.addEventListener('change', () => apply(true)));
    let timer;
    if (q) q.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(() => apply(true), 120); });
    if (all) all.addEventListener('click', () => { expanded = true; apply(false); });
    $('[data-ex-reset]').addEventListener('click', () => {
      country = ''; if (q) q.value = ''; if (budget) budget.value = ''; if (type) type.value = ''; if (live) live.checked = false; if (sort) sort.value = 'featured';
      apply(true);
    });
    if (filtering() && limit) expanded = true;
    // on phones the extra filters fold away until asked for
    const more = $('[data-ex-more]');
    if (more && matchMedia('(max-width:720px)').matches) more.open = false;
    const badge = $('[data-ex-active]');
    const extra = () => [budget && budget.value, type && type.value, live && live.checked, sort && sort.value !== 'featured'].filter(Boolean).length;
    [budget, type, sort, live].forEach(el => el && el.addEventListener('change', () => { if (badge) badge.textContent = extra() ? String(extra()) : ''; }));
    if (badge) badge.textContent = extra() ? String(extra()) : '';
    apply(false);
  });
}

// site assistant: answers from the site's own data via /api/chat
{
  const T = window.fbT || (x => x);
  const box = document.querySelector('[data-chat]');
  if (box) {
    const launch = box.querySelector('.chat-launch'), panel = box.querySelector('.chat-panel');
    const log = box.querySelector('.chat-log'), form = box.querySelector('.chat-form');
    const input = box.querySelector('textarea'), sendBtn = box.querySelector('.chat-send');
    const starters = box.querySelector('.chat-starters');
    const KEY = 'fb-chat';
    let history = [];
    try { history = JSON.parse(sessionStorage.getItem(KEY) || '[]'); } catch (e) { history = []; }
    const save = () => { try { sessionStorage.setItem(KEY, JSON.stringify(history.slice(-20))); } catch (e) {} };

    const esc = t => t.replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const inline = t => esc(t)
      .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, (m, a, u) => `<a href="${u}"${u.includes(location.host) ? '' : ' rel="noopener" target="_blank"'}>${a}</a>`)
      .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    const render = text => text.trim().split(/\n{2,}/).map(block => {
      const lines = block.split('\n');
      if (lines.every(l => /^\s*[-*•]\s+/.test(l))) return '<ul>' + lines.map(l => `<li>${inline(l.replace(/^\s*[-*•]\s+/, ''))}</li>`).join('') + '</ul>';
      return `<p>${lines.map(l => inline(l.replace(/^#+\s*/, ''))).join('<br>')}</p>`;
    }).join('');

    const AVA = '/static/img/birdie.svg';
    const add = (role, text, cls) => {
      const el = document.createElement('div');
      el.className = 'msg ' + (cls || (role === 'user' ? 'msg-user' : 'msg-bot'));
      if (role === 'user') { el.textContent = text; log.append(el); }
      else {
        if (text) el.innerHTML = render(text);
        const row = document.createElement('div');
        row.className = 'msg-row';
        const img = document.createElement('img');
        img.className = 'chat-ava'; img.src = AVA; img.alt = ''; img.width = 28; img.height = 28;
        row.append(img, el); log.append(row);
      }
      log.scrollTop = log.scrollHeight; return el;
    };
    const typing = () => {
      const el = add('assistant', '', 'msg-bot msg-typing');
      el.innerHTML = '<i></i><i></i><i></i><span class="sr-only">' + T('Birdie is checking the record') + '</span>';
      return el.parentElement;
    };
    const intro = () => add('assistant', T("Hi, I'm Birdie. Ask me about membership prices, transfer fees, course leases or how the index works. I only answer from what Fairway Bourse has on record."), 'msg-bot msg-note');
    const paint = () => { log.textContent = ''; intro(); history.forEach(m => (window.fbWrap || (x => x))(add(m.role, m.content))); starters.hidden = history.length > 0; };

    // on phones the panel fills exactly the visible screen, so the keyboard never hides the box
    const phone = window.matchMedia('(max-width:760px)');
    const vv = window.visualViewport;
    const fit = () => {
      if (panel.hidden || !phone.matches || !vv) { panel.style.height = ''; panel.style.top = ''; return; }
      panel.style.height = vv.height + 'px';
      panel.style.top = vv.offsetTop + 'px';
      log.scrollTop = log.scrollHeight;
    };
    if (vv) { vv.addEventListener('resize', fit); vv.addEventListener('scroll', fit); }

    const open = () => {
      panel.hidden = false; launch.setAttribute('aria-expanded', 'true');
      document.documentElement.classList.add('chat-open');
      if (!log.childElementCount) paint();
      fit();
      if (!phone.matches) input.focus();
    };
    const close = () => {
      panel.hidden = true; launch.setAttribute('aria-expanded', 'false');
      document.documentElement.classList.remove('chat-open'); panel.classList.remove('typing');
      if (!phone.matches) launch.focus();
    };
    launch.addEventListener('click', open);
    box.querySelector('.chat-close').addEventListener('click', close);
    box.querySelector('.chat-reset').addEventListener('click', () => { history = []; save(); paint(); input.value = ''; grow(); input.focus(); });
    panel.addEventListener('keydown', e => { if (e.key === 'Escape') close(); });
    input.addEventListener('focus', () => { panel.classList.add('typing'); setTimeout(fit, 250); });
    input.addEventListener('blur', () => { panel.classList.remove('typing'); setTimeout(fit, 250); });

    const grow = () => { input.style.height = 'auto'; input.style.height = Math.min(input.scrollHeight, 140) + 'px'; };
    input.addEventListener('input', grow);
    input.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); form.requestSubmit(); } });

    const ask = async q => {
      q = q.trim(); if (!q || sendBtn.disabled) return;
      history.push({ role: 'user', content: q }); save();
      add('user', q); starters.hidden = true; input.value = ''; grow();
      sendBtn.disabled = true;
      const wait = typing();
      let reply;
      try {
        const r = await fetch('/api/chat/', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ messages: history }) });
        const data = await r.json().catch(() => ({}));
        if (r.ok && data.reply) reply = data.reply;
        else reply = {
          not_configured: T("The assistant isn't switched on yet. Every price and source is on the club pages in the meantime."),
          rate: T("You've asked a lot of questions in a short time. Give it a few minutes and try again."),
        }[data.error || (r.status === 429 ? 'rate' : '')] || T("That didn't go through. Check your connection and try again.");
        if (r.ok && data.reply) history.push({ role: 'assistant', content: reply }); else history.pop();
        save();
      } catch (e) {
        history.pop(); save();
        reply = T("That didn't go through. Check your connection and try again.");
      }
      wait.remove(); (window.fbWrap || (x => x))(add('assistant', reply));
      sendBtn.disabled = false; input.focus();
    };
    form.addEventListener('submit', e => { e.preventDefault(); ask(input.value); });
    starters.querySelectorAll('button').forEach(b => b.addEventListener('click', () => ask(b.textContent)));
  }
}
