{

  // header: light/dark switch and the phone menu
  const root = document.documentElement;
  const themeBtn = document.querySelector('.theme-btn');
  const isDark = () => root.dataset.theme ? root.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
  const labelTheme = () => themeBtn && themeBtn.setAttribute('aria-label', isDark() ? 'Switch to light mode' : 'Switch to dark mode');
  if (themeBtn) {
    labelTheme();
    themeBtn.addEventListener('click', () => {
      root.dataset.theme = isDark() ? 'light' : 'dark';
      try { localStorage.setItem('fb-theme', root.dataset.theme); } catch (e) {}
      labelTheme();
      window.dispatchEvent(new Event('fb-theme'));
    });
  }
  const navEl = document.querySelector('.nav'), menuBtn = document.querySelector('.menu-btn');
  if (navEl && menuBtn) {
    const setMenu = open => { navEl.classList.toggle('open', open); menuBtn.setAttribute('aria-expanded', String(open)); menuBtn.textContent = open ? 'Close' : 'Menu'; };
    menuBtn.addEventListener('click', () => setMenu(!navEl.classList.contains('open')));
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && navEl.classList.contains('open')) { setMenu(false); menuBtn.focus(); } });
    navEl.querySelectorAll('nav a').forEach(a => a.addEventListener('click', () => setMenu(false)));
  }
  const CFG = window.FI_CONFIG || {};
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const sgd = n => (n == null ? '–' : 'S$' + Math.round(n).toLocaleString('en-SG'));
  const MONTHS = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
  const fmtMonth = s => { const d = new Date(s + 'T00:00:00'); return MONTHS[d.getMonth()] + ' ' + d.getFullYear(); };
  const pageLink = path => (CFG.preview ? CFG.base + path.replace(/^\//, '') + 'index.html' : path);
  const setMoney = (el, n, fallback) => {
    el.textContent = '';
    if (n == null) { el.textContent = fallback || '–'; return; }
    const c = document.createElement('span'); c.className = 'cur'; c.textContent = 'S$';
    el.append(c, Math.round(n).toLocaleString('en-SG'));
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
      if (k.indicative) {
        setMoney(out('price'), k.indicative);
        out('range').textContent = k.basis_line || '';
      } else {
        out('price').textContent = 'No recent listing';
        out('range').textContent = k.last_seen ? `Last seen asking ${sgd(k.last_seen.price)} in ${fmtMonth(k.last_seen.posted)}` : '';
      }
      const fee = k.transfer_fee;
      out('fee').textContent = fee ? sgd(fee) : 'Ask the club';
      if (payer === 'buyer') {
        out('net-label').textContent = 'Buyer pays in total';
        out('net').textContent = k.indicative && fee ? sgd(k.indicative + fee) : (k.indicative ? sgd(k.indicative) + ' plus fee' : '–');
      } else {
        out('net-label').textContent = 'Seller keeps';
        out('net').textContent = k.indicative && fee ? sgd(k.indicative - fee) : (k.indicative ? sgd(k.indicative) + ' less fee' : '–');
      }
      out('years').textContent = club.years_left + ' years';
      out('per-year').textContent = k.per_year ? sgd(k.per_year) : '–';
      const link = out('link');
      link.href = pageLink(club.url_path);
      link.textContent = `See every ${club.short} listing`;
      for (const h of $$('[data-bind="class_uid"]')) h.value = k.uid;
    };
    clubSel.addEventListener('change', () => { fillClasses(classSel, clubById(clubSel.value)); update(); });
    classSel.addEventListener('change', update);
    $$('input[name="vt-fee"]', tool).forEach(r => r.addEventListener('change', update));
    fillClasses(classSel, clubById(clubSel.value));
    update();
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
      const fig = o('ask');
      if (k.indicative) {
        set('ask-label', 'Indicative price'); setMoney(fig, k.indicative); fig.classList.remove('quiet');
      } else {
        set('ask-label', 'No listing in the last six months'); setMoney(fig, k.last_seen ? k.last_seen.price : null); fig.classList.add('quiet');
      }
      const sub = o('ask-sub'); sub.textContent = '';
      sub.append(k.indicative ? (k.basis_line || '')
        : (k.last_seen ? `Last seen asking in ${fmtMonth(k.last_seen.posted)}; too old to count` : 'No listing recorded yet'));
      if (k.vs_prior) {
        const pill = document.createElement('span');
        pill.className = 'pill ' + (k.vs_prior.pct > 0 ? 'pill-up' : 'pill-down');
        pill.textContent = `${k.vs_prior.pct > 0 ? '+' : ''}${k.vs_prior.pct}% vs ${k.vs_prior.type === 'sale' ? 'last sale' : fmtMonth(k.vs_prior.posted) + ' report'}`;
        sub.append(' ', pill);
      }
      const ls = o('last-sale');
      if (ls) { ls.textContent = k.last_sale_text || ''; ls.hidden = !k.last_sale_text; }
      set('fee', k.transfer_fee ? sgd(k.transfer_fee) : 'Ask the club');
      set('sub', k.subscription ? 'S$' + k.subscription.toLocaleString('en-SG', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : 'Ask the club');
      set('per-year', k.per_year ? sgd(k.per_year) : '–');
      for (const h of $$('[data-bind="class_uid"]')) h.value = k.uid;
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

  // forms: insert-only into Supabase when configured
  for (const form of $$('form[data-form]')) {
    form.addEventListener('submit', async ev => {
      ev.preventDefault();
      const msg = $('.form-msg', form);
      msg.className = 'form-msg';
      const invalid = [...form.elements].find(el => el.willValidate && !el.checkValidity());
      if (invalid) { msg.textContent = 'Please complete: ' + ((form.querySelector(`label[for="${invalid.id}"]`) || {}).textContent || invalid.name) + '.'; msg.classList.add('err'); invalid.focus(); return; }
      const row = {};
      const fd = new FormData(form);
      for (const [k, v] of fd.entries()) {
        if (k === 'clubs') (row.clubs = row.clubs || []).push(v);
        else row[k] = v;
      }
      if (row.price) row.price = Number(row.price);
      row.page = location.pathname;
      if (!CFG.supabase_url || !CFG.supabase_anon_key) {
        msg.textContent = 'This preview is not connected to a database yet, so nothing was sent.';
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
        form.reset();
        msg.textContent = { owner_signups: 'Done. We will email you when the price moves.', sale_reports: 'Sale price received. Thank you.', broker_claims: 'Profile claim received. We will email you to verify it.' }[form.dataset.form] || 'Sent.';
        msg.classList.add('ok');
      } catch (e) {
        msg.textContent = 'That did not go through. Check your connection and try again.';
        msg.classList.add('err');
      } finally { btn.disabled = false; }
    });
  }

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
      const many = pts.length > 8;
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
          s += `<text x="${cx}" y="${above ? cy - 14 : cy + 24}" text-anchor="${anchor}" font-size="${narrow ? 15 : 19}" font-family="Bodoni Moda, Georgia, serif" font-weight="500" fill="currentColor">${sgd(p.price)}</text>`;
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
        s += `<text x="${W - m.r}" y="${H - 14}" text-anchor="end" font-size="13" fill="currentColor" fill-opacity=".65">Now</text>`;
      }
      let svg = box.querySelector('svg');
      if (!svg) { svg = document.createElementNS(svgNS, 'svg'); box.append(svg); }
      svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
      svg.innerHTML = s;
    };
    const ro = new ResizeObserver(draw);
    ro.observe(box);
    window.addEventListener('fb-theme', draw);
  }
}
