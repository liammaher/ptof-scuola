// crawl.js: a read-only catalogue of SIDI's PTOF pages, built the way impresa-in-un-minuto
// catalogues impresainungiorno (its catalogue/README.md):
// every field of a page as data (name, kind, label, required, limit, options, what it holds now),
// the page's own words, its actions with the guard's verdict, its lists. catalogo.py import computes
// the fingerprints that count (structure and state, catalogo.py impronte), so a later crawl shows
// what the Ministry changed (drift) and what the head teacher filled; the fp here is only the pane's summary.
//
// What it never does: click, type, submit, fetch. It only reads the DOM of the page already open.
// Choices are not tried here (no scratch copy of the PTOF exists; see ../automazione.md): the crawl
// reads statically the blocks hidden now (`blk`) and whether the page's inline scripts name the
// field (`js`). Trying them is banco.py's job, offline, on copies of the pages that SIDI.istantanea
// saves (with the maintainer's OK: it writes a file to ~/Downloads); see "Offline copies" below.
//
// Install: sidi.js first (its guard stays armed and crawl.js uses SIDI.danger and SIDI.voci), then
// this file once:  python3 portale/sidi_paste.py --crawl  prints it without comments. It keeps a
// copy in sessionStorage, like sidi.js, so every later call begins
//   eval(sessionStorage.sidiJs); eval(sessionStorage.sidiCrawlJs);
//
//   SIDI.crawl('curricolo/06')      read the open page into localStorage 'catalogo:<key>'; returns
//                                   a short summary (counts, fingerprint), never the whole record
//   SIDI.catalogo()                 what is stored: key, fingerprint, counts, when
//   SIDI.catalogo('curricolo/06')   one stored record (large: only for a look at one page)
//   SIDI.allow('catalogo'); SIDI.catalogoEsporta()
//                                   save every stored record as one JSON file to ~/Downloads
//                                   (built in the page, no network; the maintainer's OK, as for any file),
//                                   then  python3 portale/catalogo.py import
//   SIDI.allow('catalogo'); await SIDI.catalogoTesto(); SIDI.catalogoParte(1) … (n)
//                                   the same export as tagged text, when the pane drops the
//                                   download; then  python3 portale/catalogo.py ricostruisci
//   SIDI.catalogoSvuota()           forget the stored records (localStorage of this origin only)
//
// Keys: a menu page is its data-path ('curricolo/06'); a detail form is its list page's key plus a
// name ('curricolo/06/ampliamento'). portale/catalogo.py PAGINE lists them all, with how to open
// each. Names of repeated rows are normalised (lista[3].checked -> lista[].checked) and merged:
// x = how many, on = how many ticked, pieni = how many hold a value.

(function installCrawl() {
  try { sessionStorage.setItem('sidiCrawlJs', '(' + installCrawl.toString() + ')()'); } catch (e) {}
  const S = window.SIDI;
  if (!S || !S.danger) return 'load sidi.js first';

  const t = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const root = () => document.querySelector('#main-container') || document.body;
  const norm = (n) => (n || '').replace(/\[\d+\]/g, '[]');
  // Not part of the page: the header (it holds the signed-in user's name: never in the repo), the
  // editor's own toolbar and dialogs, scripts. A label is often an h5 in a div.title before the
  // field's own block (the PdM, Innovazione and most detail forms): prima() looks inside siblings.
  const OUT = '#header, #footer, footer, .note-modal, .note-dialog, .note-editor, .note-toolbar, .note-popover, script, style, noscript, .navbar, #sidebar, .sidebar';
  const QUIET = /^data-(toggle|target|dismiss|original-title|parent|placement|token)$/;

  // ---- Labels ---------------------------------------------------------------------------------

  // Text of a node without the controls inside it (a label that wraps a select would otherwise
  // carry every option's text).
  const testo = (node) => {
    if (!node) return '';
    const c = node.cloneNode(true);
    c.querySelectorAll('select, textarea, script, .note-editor, .modal').forEach((x) => x.remove());
    return t(c.textContent);
  };
  const pulito = (s) => t((s || '').replace(/\*/g, '')).replace(/:$/, '').slice(0, 140);

  // The text right after a checkbox or radio, up to the next control or block.
  const dopo = (el) => {
    let s = '';
    for (let n = el.nextSibling; n && s.length < 140; n = n.nextSibling) {
      if (n.nodeType === 1 && n.matches('input, select, textarea, br, div, li, p, tr, td, ul, table, h1, h2, h3, h4, h5, h6, legend, fieldset')) break;
      s += n.nodeType === 1 ? testo(n) : n.textContent;
    }
    return t(s);
  };

  // The nearest label-like text before el: its previous siblings, then its parents' (four levels).
  const prima = (el, r) => {
    let cur = el;
    for (let up = 0; up < 5 && cur && cur !== r; up++) {
      for (let p = cur.previousElementSibling, i = 0; p && i < 4; p = p.previousElementSibling, i++) {
        if (p.matches('input, select, textarea, .note-editor, table')) break;
        const inner = p.matches('label, .control-label, legend, dt, th, h4, h5, h6, strong, b')
          ? p : p.querySelector('label:not(:has(input)), .control-label, h4, h5, h6, legend');
        const s = inner && !inner.querySelector('input, select, textarea') ? testo(inner) : '';
        if (s) return s;
      }
      cur = cur.parentElement;
    }
    return '';
  };

  // The column header of a field in a table cell.
  const colonna = (el) => {
    const td = el.closest('td, th');
    const tb = td && td.closest('table');
    const head = tb && (tb.tHead ? tb.tHead.rows[0] : tb.rows[0]);
    const th = head && head !== td.parentElement ? head.cells[td.cellIndex] : null;
    return th ? testo(th) : '';
  };

  // The row an unlabelled tick box or radio sits on. A choice in a grid is labelled only by its
  // column («Presente», «Sì») or by nothing; the row says which voce, obiettivo or RAV pair it is
  // (`righe`, one per merged row), the way the SUE's catalogue names every choice. The row is the
  // nearest container with text that holds no other choice (a radio's own group aside): a table
  // row (its cells joined with « · ») or a block (the PdM's divCoppia).
  const riga = (el) => {
    const r = root();
    for (let a = el.parentElement, i = 0; a && a !== r && i < 6; a = a.parentElement, i++) {
      const altri = [...a.querySelectorAll('input[type=checkbox], input[type=radio]')]
        .filter((x) => x !== el && !(el.type === 'radio' && x.name === el.name));
      if (altri.length) return '';
      const s = pulito(a.tagName === 'TR' ? [...a.cells].map(testo).filter(Boolean).join(' · ') : testo(a));
      if (s) return s;
    }
    return '';
  };

  // A value as kept: its words and block tags only. A pasted logo is megabytes of base64 and Word's
  // styles and comments ten times the text: images, styles, scripts, comments and every attribute out.
  const leggero = (h) => String(h || '').replace(/<!--[\s\S]*?-->/g, '')
    .replace(/<(style|script|xml)\b[\s\S]*?<\/\1\s*>/gi, '').replace(/<img\b[^>]*>/gi, '')
    .replace(/<(\/?)([a-z][\w:-]*)\b[^>]*>/gi, '<$1$2>');
  // The RAV pair a tick box stands for (compila.js numeroCoppia): div.divCoppia#coppiaPT-<area>-<pair>,
  // or a divCoppia with no id after the hidden …numPrtTrg holding the pair (the scheda attività).
  const coppiaDi = (el) => {
    const c = el.closest('.divCoppia');
    if (!c) return undefined;
    if (c.id) { const m = c.id.match(/-(\d+)$/); return m ? +m[1] : undefined; }
    const h = /\.checked$/.test(el.name || '') ? document.getElementsByName(el.name.replace(/\.checked$/, '.numPrtTrg')) : [];
    return h.length === 1 && h[0].value ? +h[0].value : undefined;
  };

  // Label of a field and whether it says required (* in the label or the field's own attributes).
  function etichetta(el, r) {
    let raw = '';
    if (el.id) { const l = r.querySelector('label[for="' + CSS.escape(el.id) + '"]'); if (l) raw = testo(l); }
    if (!raw && el.closest('label')) raw = testo(el.closest('label'));
    if (!raw && /checkbox|radio/.test(el.type)) raw = dopo(el);
    if (!raw) raw = colonna(el);
    if (!raw) raw = prima(el, r);
    if (!raw) raw = el.getAttribute('aria-label') || el.title || el.placeholder || '';
    const req = !!(el.required || el.getAttribute('aria-required') === 'true' || /\brequired\b|obbligat/i.test(el.className)
      || /\*/.test(raw));
    return { l: pulito(raw), req };
  }

  // ---- The page -------------------------------------------------------------------------------

  const tipo = (el) => {
    if (el.tagName === 'SELECT') return el.multiple ? 'select-multiple' : 'select';
    if (el.tagName === 'TEXTAREA') {
      const nx = el.nextElementSibling;
      return (nx && nx.classList.contains('note-editor')) || /summernote/i.test(el.className + ' ' + el.id) ? 'richtext' : 'textarea';
    }
    return (el.getAttribute('type') || 'text').toLowerCase();
  };

  // The nearest ancestor hidden now (display:none): a block a choice opens, a closed accordion, a
  // modal. Its id or first class names it.
  const nascostoDa = (el, r) => {
    for (let a = el.parentElement; a && a !== r.parentElement; a = a.parentElement) {
      if (getComputedStyle(a).display === 'none') return a.id ? '#' + a.id : (a.classList[0] ? '.' + a.classList[0] : a.tagName.toLowerCase());
    }
    return '';
  };
  const visibile = (el) => {
    const v = el.tagName === 'TEXTAREA' && tipo(el) === 'richtext' ? el.nextElementSibling : el;
    return !!(v && v.getClientRects().length);
  };

  // A limit given another way than maxlength: a data attribute on the field or on the editor built
  // after it (data-maxlength, data-max-length, data-max, data-limit, data-maxchars). Kept as `maxd`,
  // outside the fingerprint (catalogo.py impronte), so reading it does not look like a new form.
  const limiteDati = (el) => {
    for (const x of [el, el && el.nextElementSibling]) {
      if (!x || !x.dataset) continue;
      const d = x.dataset;
      const n = +(d.maxlength || d.maxLength || d.max || d.limit || d.maxchars || 0);
      if (n > 0) return n;
    }
    return 0;
  };
  // The limits on a checklist voce's own boxes (the Approfondimento apr_<k>, the Specificare
  // alt_<k>, an editor): {apr: 256, …} by the name's prefix. Outside the fingerprint, like maxd.
  const limitiVoce = (li) => {
    const o = {};
    for (const el of li.querySelectorAll('input, textarea, [data-maxlength], [data-max-length], [data-max], [data-limit], [data-maxchars]')) {
      if (/^(checkbox|radio|hidden|button)$/.test(el.type) && !(el.type === 'hidden' && el.maxLength > 0)) continue;
      const n = el.maxLength > 0 ? el.maxLength : limiteDati(el);
      if (n > 0) o[(el.name || el.className || el.tagName).split(/[_\s]/)[0].toLowerCase()] = n;
    }
    return Object.keys(o).length ? o : undefined;
  };

  // FNV-1a, 64 bits, as 16 hex digits.
  const fnv = (s) => {
    let h = 0xcbf29ce484222325n;
    for (let i = 0; i < s.length; i++) { h ^= BigInt(s.charCodeAt(i)); h = (h * 0x100000001b3n) & 0xffffffffffffffffn; }
    return h.toString(16).padStart(16, '0');
  };

  S.crawl = (key, { nota = '' } = {}) => {
    if (!key) return 'give the page a key: SIDI.crawl("curricolo/06"), see catalogo.py PAGINE';
    if (/Sessione scaduta/.test(document.title)) return 'Sessione scaduta: see sidi.js';
    const r = root();
    const js = [...document.scripts].filter((s) => !s.src).map((s) => s.textContent).join('\n');
    const nelJs = (el) => [el.id, (el.name || '').split(/[.[]/)[0]].some((x) => x && x.length >= 5 && js.includes(x));

    // Headings in document order: each field takes the last one seen.
    const ordine = [...r.querySelectorAll('h1, h2, h3, h4, h5, legend, .panel-title, .titolo-sezione, input, select, textarea, li.riga-voce')];
    let gruppo = '';
    const campi = new Map();
    // What the school has in each box now, one entry per box (the merged entry's id): a text's
    // value as the page holds it (HTML in an editor), a menu's chosen option, a tick with its row and
    // RAV pair. The school's data: kept out of both fingerprints and of the public structure
    // (attuale.py reads it; esporta_motore keeps only the form).
    const val = [];
    const nascosti = new Set();
    for (const el of ordine) {
      if (el.closest(OUT)) continue;
      if (!/^(INPUT|SELECT|TEXTAREA|LI)$/.test(el.tagName)) { const s = testo(el); if (s) gruppo = s.slice(0, 100); continue; }
      if (el.tagName === 'LI' || el.closest('li.riga-voce')) continue;   // checklist voci: below
      if (el.type === 'hidden') { if (el.name) nascosti.add(norm(el.name)); continue; }
      if (/^(button|submit|reset|image)$/.test(el.type)) continue;
      const k = tipo(el);
      const { l, req } = etichetta(el, r);
      const m = el.closest('.modal');
      const f = { n: norm(el.name), id: el.id && !/\d{3,}/.test(el.id) ? el.id : undefined, k, l, g: gruppo || undefined };
      if (req) f.req = true;
      if (el.maxLength > 0) f.max = el.maxLength;
      else if (limiteDati(el)) f.maxd = limiteDati(el);
      if (el.min) f.min = el.min;
      if (el.max) f.mx = el.max;
      if (/checkbox|radio/.test(k)) f.v = el.value;
      if (k.startsWith('select')) f.opt = [...el.options].map((o) => t(o.text).slice(0, 80)).slice(0, 80);
      if (k === 'file') f.accept = el.accept || '';
      if (m) f.mod = m.id || testo(m.querySelector('.modal-title')).slice(0, 60);
      const blk = m ? '' : nascostoDa(el, r);
      if (blk) f.blk = blk;
      if (nelJs(el)) f.js = true;
      const id = [f.n, f.k, f.l, f.v, f.mod].join('|');
      const prev = campi.get(id);
      const pieno = /checkbox|radio/.test(k) ? 0 : (k.startsWith('select') ? (el.selectedIndex > 0 ? 1 : 0) : (el.value ? 1 : 0));
      const on = /checkbox|radio/.test(k) && el.checked ? 1 : 0;
      const rg = /checkbox|radio/.test(k) && (!l || l === pulito(colonna(el))) ? riga(el) : '';
      if (rg && rg !== l) {
        const rr = prev ? (prev.righe = prev.righe || []) : (f.righe = []);
        if (!rr.includes(rg) && rr.length < 120) rr.push(rg);
      }
      if (/checkbox|radio/.test(k)) { if (on) val.push({ id, on: 1, r: rg || riga(el) || undefined, cp: coppiaDi(el) }); }
      else if (k.startsWith('select')) { if (el.selectedIndex > 0) val.push({ id, v: [...el.selectedOptions].map((o) => t(o.text)).join(' · ') }); }
      else if (k !== 'file' && el.value) val.push({ id, v: leggero(el.value) });
      if (prev) { prev.x = (prev.x || 1) + 1; prev.on = (prev.on || 0) + on; prev.pieni = (prev.pieni || 0) + pieno;
        prev.len = (prev.len || 0) + (el.value || '').length; if (el.disabled) prev.dis = (prev.dis || 0) + 1;
        if (!visibile(el)) prev.vis = false; continue; }
      if (on) f.on = 1;
      if (pieno) f.pieni = 1;
      if (/text|textarea|richtext|number|date|email|url/.test(k)) f.len = (el.value || '').length;
      if (k.startsWith('select') && el.selectedIndex > 0) f.val = t(el.selectedOptions[0].text).slice(0, 80);
      if (el.disabled) f.dis = 1;
      if (!visibile(el)) f.vis = false;
      campi.set(id, f);
    }
    // Editors with no named textarea next to them (built on a div): still a field.
    for (const ed of r.querySelectorAll('.note-editor')) {
      const p = ed.previousElementSibling;
      if (ed.closest('li.riga-voce') || (p && p.tagName === 'TEXTAREA' && p.name)) continue;
      const { l, req } = etichetta(ed, r);
      const html = (ed.querySelector('.note-editable') || {}).innerHTML || '';
      if (t((ed.querySelector('.note-editable') || {}).textContent)) val.push({ id: 'ed|' + campi.size, v: leggero(html) });
      campi.set('ed|' + campi.size, { n: p ? (p.id || p.getAttribute('name') || '') : '', k: 'richtext', l, req: req || undefined,
        len: t((ed.querySelector('.note-editable') || {}).textContent).length, vis: ed.getClientRects().length > 0 || undefined });
    }

    // Checklist voci (Innovazione, Inclusione, Continuità, Internazionalizzazione, Benessere,
    // Territorio): one entry per voce, from sidi.js's reader, plus the select's options once.
    const liVoce = Object.fromEntries([...r.querySelectorAll('li.riga-voce')].map((li) => [li.dataset.k, li]));
    const voci = (S.voci ? S.voci() : []).map((v) => ({ k: v.k, l: v.label.slice(0, 140), tipo: v.tipo, on: v.ticked || undefined,
      stato: v.stato || undefined, len: v.testo || undefined, att: v.attivita || undefined, lista: v.lista || undefined,
      ripetibile: v.ripetibile || undefined, max: liVoce[v.k] ? limitiVoce(liVoce[v.k]) : undefined }));
    const vociVal = [...r.querySelectorAll('li.riga-voce')].map((li) => {
      const h = li.querySelector('[name^="apr_"]'), e = li.querySelector('[data-contenuto]'), ed = li.querySelector('.note-editable');
      const sel = li.querySelector('select'), alt = li.querySelector('input[name^="alt_"]'), box = li.querySelector('input.chk-voce');
      const o = { k: li.dataset.k, on: box && box.checked ? 1 : undefined,
        stato: sel && sel.selectedIndex > 0 ? t(sel.selectedOptions[0].text) : undefined,
        testo: leggero((h && h.value) || (e && e.getAttribute('data-contenuto')) || (ed && t(ed.textContent) ? ed.innerHTML : '')) || undefined,
        specificare: alt && alt.value ? alt.value : undefined,
        att: [...li.querySelectorAll('.attivita-voce tbody tr')].map((x) => t(x.textContent).slice(0, 200)).filter(Boolean) };
      if (!o.att.length) delete o.att;
      return o;
    }).filter((o) => o.on || o.stato || o.testo || o.specificare || o.att);
    const selVoce = r.querySelector('li.riga-voce select');
    const statiVoce = selVoce ? [...selVoce.options].map((o) => t(o.text)) : undefined;

    // Actions: every link or button with what the guard says of it. Ids are dropped, only the
    // data attribute names kept, so 33 rows' "modifica" links are one entry with x = 33.
    const azioni = new Map();
    for (const b of r.querySelectorAll('a, button, input[type=button], input[type=submit]')) {
      if (b.closest(OUT) && !b.closest('.modal')) continue;
      // A link the school wrote in a text (a voce's Approfondimento holds the school's website) is
      // state, not the Ministry's form: on a page copy the editor's text sits on its source box.
      if (b.closest('.note-editable, [class*=summernote], [id^=summernote]')) continue;
      const dati = [...b.attributes].filter((a) => a.name.startsWith('data-') && !QUIET.test(a.name));
      const txt = testo(b).slice(0, 60) || b.value || b.title || (b.querySelector('i, span') || {}).className || '';
      if (!txt && !dati.length) continue;
      const path = (b.dataset.path || '').replace(/\/\d+$/, '/<n>');
      const href = (b.getAttribute('href') || '').startsWith('/') ? b.getAttribute('href').split('?')[0].replace(/\/\d+(?=\/|$)/g, '/<n>') : '';
      const a = { t: t(txt), d: dati.map((x) => x.name.slice(5)).filter((x) => x !== 'path').join(' ') || undefined,
        path: path || undefined, href: href || undefined, guard: S.danger(b) || undefined, mod: b.closest('.modal') ? 1 : undefined };
      const id = [a.t, a.d, a.path, a.href].join('|');
      const prev = azioni.get(id);
      if (prev) prev.x = (prev.x || 1) + 1; else azioni.set(id, a);
    }

    // Lists: a table's column headers and how many rows it has now.
    const tabelle = [...r.querySelectorAll('table')].filter((tb) => !tb.closest(OUT) && !tb.closest('li.riga-voce')).map((tb) => {
      const head = tb.tHead ? tb.tHead.rows[0] : tb.rows[0];
      return { col: head ? [...head.cells].map((c) => testo(c).slice(0, 60)) : [],
        righe: tb.tBodies.length ? [...tb.tBodies].reduce((n, b) => n + b.rows.length, 0) : Math.max(0, tb.rows.length - 1) };
    }).filter((x) => x.col.join('') || x.righe);

    // The page's own words: notes, notices, help (never a field's content).
    const note = [...new Set([...r.querySelectorAll('p, .alert, .help-block, .nota, .note, small, .text-info, .text-muted, .avviso-salva')]
      .filter((p) => !p.closest(OUT) && !p.closest('td, .note-editable, li.riga-voce') && !p.querySelector('input, select, textarea'))
      .map((p) => testo(p)).filter((s) => s.length > 25).map((s) => s.slice(0, 300)))].slice(0, 60);
    // Character limits the inline scripts set (Summernote has no maxlength attribute).
    // Also Summernote's own options (maxTextLength, maxChars) and "N caratteri" in a message.
    const limiti = [...new Set((js.match(/(?:max(?:length|chars|caratteri|Len|TextLength)|limit[ae]?|lunghezza)\W{1,4}\d{2,6}|\d{2,6} caratteri/gi) || []).map((x) => t(x)))].slice(0, 20);

    // The editors' own limit (no maxlength in the DOM): Summernote's maxTextLength and the
    // summernote-cleaner plugin's limitChars. Both 0 on every page on 5 December 2026, read from
    // $.summernote.options (set in application.min.js); 0 = no limit. Kept outside the
    // fingerprint; `catalogo.py check` flags a page where either is no longer 0.
    const so = (window.jQuery && jQuery.summernote && jQuery.summernote.options) || null;
    const editor = so && r.querySelector('.note-editor, [id^=summernote], .summernote') ? {
      maxTextLength: so.maxTextLength,
      limitChars: Number(((so.cleaner || {}).limitChars) ?? ((window.cleaner || {}).limitChars) ?? NaN),
    } : undefined;

    const lista = [...campi.values()];
    const indice = new Map([...campi.keys()].map((id, i) => [id, i]));
    // A list's rows as the page shows them (each cell's text): the titles of the school's records.
    const righeTab = [...r.querySelectorAll('table')].filter((tb) => !tb.closest(OUT) && !tb.closest('li.riga-voce'))
      .map((tb) => [...(tb.tBodies.length ? [...tb.tBodies].flatMap((b) => [...b.rows]) : [...tb.rows].slice(1))]
        .slice(0, 300).map((tr) => [...tr.cells].map((c) => testo(c).slice(0, 200))).filter((c) => c.join('')));
    const valori = { campi: val.map(({ id, ...o }) => ({ c: indice.get(id), ...o })), voci: vociVal,
      righe: righeTab.some((x) => x.length) ? righeTab : undefined };
    const struttura = [
      ...lista.map((f) => [f.n, f.k, f.l, f.req ? '*' : '', f.max || '', f.v || '', (f.opt || []).join('/'), f.mod || ''].join('|')),
      ...voci.map((v) => [v.k, v.l, v.tipo].join('|')), (statiVoce || []).join('/'),
      ...[...azioni.values()].map((a) => [a.t, a.d, a.path, a.href].join('|')),
      ...tabelle.map((x) => x.col.join('/')),
    ].sort().join('\n');
    const stato = [
      ...lista.map((f) => [f.n, f.l, f.v, f.on, f.pieni, f.len, f.val, f.x].join('|')),
      ...voci.map((v) => [v.k, v.on, v.stato, v.len, v.att].join('|')),
      ...tabelle.map((x) => x.righe),
    ].join('\n');

    const rec = {
      key, crawled: new Date().toISOString(), url: location.pathname,
      menu: ((document.querySelector('li.active > a[data-path], a[data-path].active') || {}).dataset || {}).path,
      // Every active menu link (top and side): menu above is only the area. A POSTed page's URL is
      // /PTOF/index, so this is what tells the page from its URL-less siblings.
      attivi: [...new Set([...document.querySelectorAll('li.active > a[data-path], a[data-path].active')].map((a) => a.dataset.path))],
      // The whole side menu (path and text): `catalogo.py check` holds every entry to PAGINE, so a page
      // the Ministry adds to the menu is noticed (impresa-in-un-minuto's wizard.js lists every operation).
      // Kept out of the fingerprint: the menu is the area's, not the page's.
      menuVoci: [...document.querySelectorAll('.menu-list a[data-path]')].map((a) => ({ p: a.dataset.path, t: testo(a).slice(0, 80) })),
      // Each «Eventuale allegato» slot in page order: the file attached now, '' for none (its
      // pan-file-presente panel hidden). `catalogo.py check` gives each one a state (dizionario.ALLEGATI).
      allegati: (() => {
        const bs = [...document.querySelectorAll('button')].filter((b) => /Eventuale allegato/.test(b.textContent));
        const pans = [...document.querySelectorAll('.pan-file-presente')];
        const dopo = (a, b) => !!(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
        const out = bs.map((b, i) => {
          const p = pans.find((x) => dopo(b, x) && (!bs[i + 1] || dopo(x, bs[i + 1])));
          if (!p || p.style.display === 'none' || getComputedStyle(p).display === 'none') return '';
          const t = p.querySelector('.allegato_title');
          return t ? testo(t).replace(/^Allegato:\s*/, '').trim() : '';
        });
        return out.length ? out : undefined;
      })(),
      // «Priorità desunte dal RAV»: each pair's area code, number, year (its div's class) and texts,
      // the hidden textAreaPriorita-<area>-<n> / textAreaTraguardi-…: rav_sintesi.py numbers the RAV's
      // pairs by them. The school's data, kept out of both fingerprints and of the public structure.
      coppie: (() => {
        const out = [...document.querySelectorAll('input[type=hidden][name^="textAreaPriorita-"]')].map((el) => {
          const m = /^textAreaPriorita-(\d+)-(\d+)$/.exec(el.name);
          if (!m) return null;
          const t = document.getElementsByName('textAreaTraguardi-' + m[1] + '-' + m[2])[0];
          const d = el.closest('.divCoppia');
          const anno = ((d ? d.className : '').match(/\b(\d{6})\b/) || [])[1] || '';
          return { area: +m[1], n: +m[2], anno, priorita: el.value, traguardo: t ? t.value : '' };
        }).filter(Boolean);
        return out.length ? out : undefined;
      })(),
      // The first heading that is not the site banner ("SIDI PTOF - Piano Triennale Offerta
      // Formativa" was every record's titolo on 5 December 2026).
      titolo: ([...r.querySelectorAll('h1, h2, h3, h4, .titolo-sezione, .panel-title')]
        .filter((h) => !h.closest(OUT)).map((h) => testo(h)).find((x) => x && !/^SIDI PTOF\b/.test(x)) || '').slice(0, 120),
      fp: fnv(struttura), statoFp: fnv(stato),   // the pane's summary only: import recomputes both
      campi: lista, voci: voci.length ? voci : undefined, statiVoce,
      azioni: [...azioni.values()], tabelle, note, limiti: limiti.length ? limiti : undefined, editor,
      nascosti: [...nascosti].sort(), nota: nota || undefined,
      valori,   // always present: a record without it was crawled before plugin 0.6.5
      troncato: lista.length > 1500 || undefined,
    };
    const json = JSON.stringify(rec);
    try { localStorage.setItem('catalogo:' + key, json); } catch (e) { return 'not stored: ' + e.message; }
    return { key, fp: rec.fp, statoFp: rec.statoFp, menu: rec.menu, campi: lista.length,
      obbligatori: lista.filter((f) => f.req).length, nascosti: lista.filter((f) => f.vis === false).length,
      voci: voci.length, azioni: rec.azioni.length, bloccate: rec.azioni.filter((a) => a.guard).length,
      tabelle: tabelle.length, note: note.length, kb: Math.round(json.length / 1024) };
  };

  const chiavi = () => Object.keys(localStorage).filter((k) => k.startsWith('catalogo:')).sort();

  S.catalogo = (key) => {
    if (key) return JSON.parse(localStorage.getItem('catalogo:' + key) || 'null');
    return chiavi().map((k) => { const r = JSON.parse(localStorage.getItem(k));
      return [r.key, r.fp, r.campi.length, (r.voci || []).length, r.crawled.slice(0, 16)].join(' '); });
  };

  // One JSON file with every stored record, built here and saved through an <a download> of a
  // blob: no request leaves the page. The guard lets it through once, after SIDI.allow('catalogo').
  S.catalogoEsporta = () => {
    if (!S.allowed.catalogo) return 'needs SIDI.allow("catalogo") first, with the maintainer\'s OK (it saves a file to ~/Downloads)';
    const pagine = chiavi().map((k) => JSON.parse(localStorage.getItem(k)));
    if (!pagine.length) return 'nothing crawled yet';
    const nome = 'sidi-catalogo-' + new Date().toISOString().slice(0, 10) + '.json';
    const blob = new Blob([JSON.stringify({ portale: location.origin + '/PTOF/', esportato: new Date().toISOString(), pagine })],
      { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = nome;
    document.body.appendChild(a);
    a.click();
    a.remove();
    S.allowed.catalogo = false;
    return 'saving ' + nome + ' (' + pagine.length + ' pages, ' + Math.round(blob.size / 1024) + ' kB): then python3 portale/catalogo.py import. '
      + 'If it is not in ~/Downloads within a few seconds, the pane dropped it: SIDI.allow("catalogo"); await SIDI.catalogoTesto()';
  };

  // When the pane drops the download. On 5 December 2026 catalogoEsporta() answered "saving …" and
  // no file came: no prompt, SIDI.blocked empty, a visible <a download> clicked by hand did the same.
  // The same export then comes out as text: gzip + base64, in parts of PARTE characters, one
  // javascript_tool call each (20,400 went through whole). Each part is tagged
  //   SIDICAT <id> <i>/<n>:<base64>
  // so `python3 portale/catalogo.py ricostruisci` finds the parts in the session transcript and
  // rebuilds the file: never retype base64. The gzip checksum proves the parts came through whole.
  // No request leaves the page. It is still the export, so it needs the same OK (SIDI.allow).
  // Read every part before navigating: a page load drops window.SIDI and the text with it.
  const PARTE = 20000;
  S.catalogoTesto = async () => {
    if (!S.allowed.catalogo) return 'needs SIDI.allow("catalogo") first, with the maintainer\'s OK (it is the export, as text)';
    const pagine = chiavi().map((k) => JSON.parse(localStorage.getItem(k)));
    if (!pagine.length) return 'nothing crawled yet';
    const txt = JSON.stringify({ portale: location.origin + '/PTOF/', esportato: new Date().toISOString(), pagine });
    const gz = new Uint8Array(await new Response(new Blob([txt]).stream().pipeThrough(new CompressionStream('gzip'))).arrayBuffer());
    let bin = '';
    for (let i = 0; i < gz.length; i += 0x8000) bin += String.fromCharCode.apply(null, gz.subarray(i, i + 0x8000));
    const b64 = btoa(bin);
    S.allowed.catalogo = false;
    S._testo = { id: Date.now().toString(36), b64, n: Math.ceil(b64.length / PARTE) };
    return { pagine: pagine.length, kB: Math.round(txt.length / 1024), base64: b64.length, parti: S._testo.n,
      poi: 'SIDI.catalogoParte(1) … SIDI.catalogoParte(' + S._testo.n + '), one call each; then python3 portale/catalogo.py ricostruisci' };
  };
  S.catalogoParte = (i) => {
    const x = S._testo;
    if (!x) return 'run await SIDI.catalogoTesto() first (on this page load)';
    if (!(i >= 1 && i <= x.n)) return 'parts are 1 to ' + x.n;
    return 'SIDICAT ' + x.id + ' ' + i + '/' + x.n + ':' + x.b64.slice((i - 1) * PARTE, i * PARTE);
  };

  // ---- Offline copies, for banco.py ----------------------------------------------------------
  // SUE tries every choice on a scratch draft. The PTOF has none, so banco.py tries them on copies
  // of the pages in a local browser with the network cut off. The maintainer's OK, 5 December 2026 night,
  // for saving these copies to ~/Downloads; still SIDI.allow('istantanea') on each page load.
  //
  //   SIDI.identita(el)          a box as the crawl names it: n, k, l, v, riga, mod, voce (banco.py
  //                              joins its results to the catalogue with it)
  //   SIDI.fileDellaPagina()     the page's own scripts and style sheets (paths only)
  //   SIDI.allow('istantanea'); SIDI.salvaAsset('/PTOF/assets/application.min.js')
  //                              save one of them: a same-origin <a download>, like SIDI.salvaPdf
  //   SIDI.allow('istantanea'); SIDI.istantanea('curricolo/06')
  //                              save this page as ptof-istantanea--<key>.html: the live values,
  //                              ticks and editor texts written into the markup, each editor put
  //                              back on its source box (the copy's scripts build it again), and
  //                              scrubbed: the header removed, every word only the header shows
  //                              (the signed-in name) replaced by UTENTE everywhere, the session
  //                              token by TOKEN. Built in the page, saved as a data: URL (the
  //                              pane drops blob downloads): no request.
  //   The pane also drops some downloads silently (8 of 54 on 5 December 2026): wait 5 s after
  //   istantanea before navigating away, then check ~/Downloads (banco.py raccogli lists what is
  //   missing) and take the missing pages again.
  S.identita = (el) => {
    const r = root();
    const k = tipo(el);
    const { l } = etichetta(el, r);
    const m = el.closest('.modal');
    const rg = /checkbox|radio/.test(k) && (!l || l === pulito(colonna(el))) ? riga(el) : '';
    const li = el.closest('li.riga-voce');
    return { n: norm(el.name), id: el.id && !/\d{3,}/.test(el.id) ? el.id : undefined, k, l,
      v: /checkbox|radio/.test(k) ? el.value : undefined, riga: rg && rg !== l ? rg : undefined,
      mod: m ? (m.id || testo(m.querySelector('.modal-title')).slice(0, 60)) : undefined,
      voce: li ? li.dataset.k : undefined };
  };
  S.fileDellaPagina = () => ({
    script: [...document.scripts].filter((x) => x.src).map((x) => new URL(x.src).pathname),
    css: [...document.querySelectorAll('link[rel=stylesheet]')].map((x) => new URL(x.href).pathname),
  });
  S.salvaAsset = (path) => {
    if (!S.allowed.istantanea) return 'needs SIDI.allow("istantanea") first, with the maintainer\'s OK (it saves a file to ~/Downloads)';
    if (!/^\/PTOF\/assets\/[\w./-]+$/.test(path || '')) return 'only files under /PTOF/assets/';
    const a = document.createElement('a');
    a.href = path;
    a.download = path.split('/').pop();
    document.body.appendChild(a);
    a.click();
    a.remove();
    return 'saving ' + a.download + ' to ~/Downloads';
  };
  S.istantanea = (key) => {
    if (!S.allowed.istantanea) return 'needs SIDI.allow("istantanea") first, with the maintainer\'s OK (it saves a file to ~/Downloads)';
    if (!key) return 'give the page its catalogue key, as for SIDI.crawl';
    if (/Sessione scaduta/.test(document.title)) return 'Sessione scaduta: see sidi.js';
    const vivi = [...document.querySelectorAll('input, select, textarea, option')];
    const c = document.documentElement.cloneNode(true);
    const copia = [...c.querySelectorAll('input, select, textarea, option')];
    if (vivi.length !== copia.length) return 'the copy lost boxes: ' + vivi.length + ' / ' + copia.length;
    vivi.forEach((e, i) => {
      const k = copia[i];
      if (e.tagName === 'OPTION') { if (e.selected) k.setAttribute('selected', ''); else k.removeAttribute('selected'); return; }
      if (e.type === 'checkbox' || e.type === 'radio') { if (e.checked) k.setAttribute('checked', ''); else k.removeAttribute('checked'); return; }
      if (e.tagName === 'TEXTAREA') { k.textContent = e.value; return; }
      if (e.tagName === 'INPUT' && !/^(file|password)$/.test(e.type)) k.setAttribute('value', e.value);
    });
    let editori = 0;
    for (const ed of c.querySelectorAll('.note-editor')) {
      const src = ed.previousElementSibling;
      const html = (ed.querySelector('.note-editable') || {}).innerHTML || '';
      if (src && !src.classList.contains('note-editor')) {
        if (src.tagName === 'TEXTAREA') src.textContent = html; else src.innerHTML = html;
        src.style.removeProperty('display');
        if (!src.getAttribute('style')) src.removeAttribute('style');
      }
      ed.remove();
      editori++;
    }
    c.querySelectorAll('.datepicker.dropdown-menu, .modal-backdrop, .note-popover, .tooltip, .popover').forEach((x) => x.remove());
    // sidi.js and this file, if a page holds them as script tags (the bench does): not the page's own
    c.querySelectorAll('script:not([src])').forEach((x) => { if (/sessionStorage\.setItem\('sidi(Crawl)?Js'/.test(x.textContent)) x.remove(); });
    const corpo = c.querySelector('body');
    if (corpo) corpo.classList.remove('modal-open');
    // A dialog left open (or a stray "in" class on a hidden one) would read as shown on the copy:
    // every .modal starts closed, as when the page loads.
    c.querySelectorAll('.modal').forEach((x) => { x.classList.remove('in', 'show'); x.style.removeProperty('display');
      if (!x.getAttribute('style')) x.removeAttribute('style'); });
    for (const x of c.querySelectorAll('script[src], link[href]')) {
      const at = x.tagName === 'SCRIPT' ? 'src' : 'href';
      try { x.setAttribute(at, new URL(x.getAttribute(at), location.href).pathname); } catch (e) { x.remove(); }
    }
    // The header holds the signed-in name: its words are read here only to be blanked, never returned.
    const head = document.querySelector('#header');
    const W = /[\p{L}\p{N}][\p{L}\p{N}'.-]{2,}/gu;
    // Elsewhere = visible text outside the header, the title, and every attribute outside the header
    // but a box's value (so «PTOF» in the page's URLs stays, and a name kept in a hidden box goes).
    const attributi = head ? [...document.querySelectorAll('*')].filter((e) => !head.contains(e))
      .flatMap((e) => [...e.attributes].filter((x) => x.name !== 'value').map((x) => x.value)).join(' ') : '';
    const fuori = new Set(head ? [((document.body.innerText || '').replace(head.innerText, '')), document.title, attributi]
      .flatMap((x) => x.match(W) || []) : []);
    const parole = head ? [...new Set(head.innerText.match(W) || [])].filter((w) => !fuori.has(w)) : [];
    c.querySelectorAll('#header, header').forEach((x) => x.remove());
    c.querySelectorAll('[id*=utente], [class*=utente]').forEach((x) => { if (!x.closest('form') && !x.querySelector('input, select, textarea')) x.remove(); });
    const segreti = [...document.querySelectorAll('input[name], meta[name]')]
      .filter((e) => /token|csrf/i.test(e.getAttribute('name'))).map((e) => e.value || e.content).filter((v) => v && v.length >= 8);
    let html = '<!DOCTYPE html>\n<!-- ptof-istantanea key=' + key + ' path=' + location.pathname + ' presa=' + new Date().toISOString() + ' -->\n' + c.outerHTML;
    for (const x of segreti) html = html.split(x).join('TOKEN');
    html = html.replace(/([?&;]token=)[^&"'\s<]+/gi, '$1TOKEN');
    let utente = 0;
    for (const w of parole) {
      const re = new RegExp('(^|[^\\p{L}\\p{N}])' + w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '(?=$|[^\\p{L}\\p{N}])', 'gu');
      html = html.replace(re, (m0, a) => { utente++; return a + 'UTENTE'; });
    }
    const nome = 'ptof-istantanea--' + key.replace(/#/g, '~').replace(/[^\w~-]+/g, '_') + '.html';
    // A data: URL, not a blob: the pane drops blob downloads (the catalogue export, 5 December 2026).
    const byte = new TextEncoder().encode(html);
    let bin = '';
    for (let i = 0; i < byte.length; i += 0x8000) bin += String.fromCharCode.apply(null, byte.subarray(i, i + 0x8000));
    const a = document.createElement('a');
    a.href = 'data:text/html;charset=utf-8;base64,' + btoa(bin);
    a.download = nome;
    document.body.appendChild(a);
    a.click();
    a.remove();
    return { nome, kB: Math.round(byte.length / 1024), caselle: vivi.length, editori, token: segreti.length, parole: parole.length, utente };
  };

  S.catalogoSvuota = () => { const k = chiavi(); k.forEach((x) => localStorage.removeItem(x)); return k.length + ' records forgotten'; };

  return 'crawl ready (' + chiavi().length + ' pages stored)';
})();
