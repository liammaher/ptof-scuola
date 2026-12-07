// compila.js: the in-page filler for SIDI's PTOF app, impresa-in-un-minuto's inpage.js for this
// portal. It fills one page from its part of the fill plan (portale/piano/), reads every value
// back, and presses that page's Salva. Paste it after sidi.js and crawl.js (it names each box with
// SIDI.identita, the way the catalogue does), on every page load:
//     eval(sessionStorage.sidiJs); eval(sessionStorage.sidiCrawlJs); eval(sessionStorage.sidiCompilaJs);
//
//   COMPILA.applica(pagina)        set every passo of the plan's page (pagina = {chiave, passi});
//                                  stops at the first box it can't name exactly once. Then reads
//                                  everything back. Returns {ok, fatti, errore?, diversi[], bloccati[]}
//   COMPILA.rileggi(pagina)        the read-back alone (after Salva, on a fresh load): {ok, diversi[]}
//   COMPILA.salva()                press the page's Salva, only after an applica that ended ok on
//                                  this page load. It arms the guard for exactly one save
//                                  (SIDI.allow('salva')): the button, then one form submit that
//                                  neither deletes nor imports. The page then navigates, so the
//                                  call may end with the tool's "context destroyed": on the new
//                                  page SIDI.salvati() (sessionStorage) lists the save, with the
//                                  plan's page key. Then COMPILA.rileggi on a fresh load.
//   COMPILA.salva({prova: true})   the rehearsal (the offline bench): press Salva with the guard
//                                  unarmed; {salverebbe: true} when the page's own checks passed and
//                                  it tried to send, {errori: [...]} with the page's messages if not
//   COMPILA.apriScheda(voce, titolo) the scheda of a Lista attività voce: if the voce lists an
//                                  activity with this title, its pencil (the saved one: a read-back, a
//                                  resumed run); else a new one, ticking the voce if needed and pressing
//                                  its Aggiungi attività. The guard is armed for exactly that one link
//                                  and that one id (SIDI.allow('aggiungi')); the page navigates to the
//                                  scheda; its own «modifiche non salvate» question is answered yes
//                                  only for this. Never /elimina, never /salva. {aperta, esistente}
//   COMPILA.apriNuovo(attr, ritrova, {soloEsistente})  a new record of a list (the plan's `nuovo`,
//                                  e.g. 'percorso'): its one data-<attr>="0" link, the guard armed for
//                                  exactly that click. With the plan's `ritrova`, a row the list
//                                  already shows under that title (saved by an earlier run, or before
//                                  the read-back) is opened instead (SIDI.open): {aperta, esistente};
//                                  soloEsistente (the read-back) never opens the blank form
//   COMPILA.ritrova(ritrova)       the list's saved rows with that title, [{titolo, valore}]
//   COMPILA.scheda()               on the opened scheda: its voce (the yellow band) and its boxes'
//                                  labels, for the plan's check that it is the scheda the Guida
//                                  Operativa describes (portale/piano, SCHEDA) before any filling
//   COMPILA.deriva(key, fp)        the drift gate, before filling a page: crawl it as the catalogue
//                                  did, fingerprint its form (COMPILA.impronta, catalogo.impronte's
//                                  fp) and compare with the plan's: {uguale, fp, atteso}
//   COMPILA.controllaPiano(ptof)   on the PTOF home, before the first page: the plan's ptof
//                                  ({triennio, anno}) against «Triennio di riferimento … Anno di
//                                  Aggiornamento … Stato», which must be IN LAVORAZIONE. {ok} or
//                                  {ok: false, diversi[]}. A real Salva or Pubblica refuses until
//                                  it passed in this tab
//   COMPILA.anteprima()            on Gestisci piano, after Genera PTOF is saved: «Scarica Anteprima»,
//                                  the PTOF as it would be published, one download to ~/Downloads (the
//                                  guard lets exactly that #frm submit through). {scaricata, at}. Then
//                                  pdf_check.py anteprima, and the user reads it before their «sì». A real
//                                  Pubblica refuses until one was downloaded in this tab after the
//                                  last Salva. COMPILA.anteprima({prova: true}): pressed, nothing sent
//   COMPILA.ultimo                 the last result
//
// A passo (the plan writes them; see portale/piano/__init__.py):
//   {campo: {n, id, k, l, v, riga, mod, voce, 'l~'}   SIDI.identita's keys: all given must match;
//    'l~' the label contains these words (folded), 'q~' the field's title above the box does: the
//    scheda attività, named by the Guida Operativa's words
//    fa: 'spunta' | 'scegli' | 'testo' | 'html', valore, attesa?}
//   spunta  a checkbox to true / false (a click, so the page's own handlers run: a voce's tick
//           opens its Stato and Approfondimento)
//   scegli  a select's option (by its text, or its value), or a radio (campo names it with v)
//   testo   an input or a plain textarea
//   html    a Summernote editor, through its own API ($(textarea).summernote('code', html))
//   voce    a checklist voce (Benessere, Inclusione, Continuità, Internazionalizzazione,
//           Innovazione…): {voce: 'BEN|001|2|1', fa: 'voce', spunta, stato?, approfondimento?}.
//           The tick is a click (the page opens the voce's tendina and enables its boxes); the
//           Stato is the voce's .sta-voce menu; the Approfondimento is its .summernote-voce editor
//           (a div), whose text the page keeps in the hidden apr_<voce> input that Salva sends
//
//   rimuovi a PdM obiettivo the plan names: {riga: 'words of its text', fa: 'rimuovi', motivo}. Its
//           trash link and the «Conferma cancellazione» modal's Elimina, the guard armed for those
//           two clicks only (SIDI.allow('rimuovi')); the row goes with the page's Salva
//   obiettivo a new PdM obiettivo di processo: {area: '33' (data-codarearav), fa: 'obiettivo',
//           valore: its text}. Already linked in that area (the same words, whatever the accents and
//           punctuation): nothing. There as an unticked RAV box: the box is ticked. Otherwise the
//           area's «Aggiungi nuovo obiettivo di processo», the text in the pop-up, «Conferma», the
//           guard armed for those two clicks only (SIDI.allow('obiettivo')); the row goes with Salva
//
// What it never does: fetch or XHR, open or navigate (Claude does that with SIDI.go / SIDI.open),
// Pulisci, Importa, Elimina (but the plan's rimuovi), Procedi, and Pubblica but through
// COMPILA.pubblica with their «sì». The guard in sidi.js still stops all of them; this file arms it for
// one Salva, one new scheda, one rimuovi, one new obiettivo, one preview download, one Pubblica.
(function install() {
  try { sessionStorage.setItem('sidiCompilaJs', '(' + install.toString() + ')()'); } catch (e) {}
  const S = window.SIDI;
  if (!S || !S.identita) throw new Error('compila.js needs sidi.js and crawl.js first');
  const C = (window.COMPILA = window.COMPILA || {});
  const t = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const fold = (s) => t(s).normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase();
  // A row edited in the page's pop-up (modello-organizzativo/02): the plan's entry says modale; its
  // boxes are named, filled and saved inside the open pop-up only (the page holds a hidden copy of
  // every row's boxes).
  let ambito = null;
  const root = () => ambito || document.querySelector('#main-container') || document.body;
  const modaleAperta = () => [...document.querySelectorAll('.modal')]
    .find((m) => m.getClientRects().length && m.querySelector('.btnConferma'));
  function nelModale(pagina) {
    const m = modaleAperta();
    if (!m) throw new Error('no pop-up open: open the row first');
    if (pagina.record) {
      const testi = [m.textContent, ...[...m.querySelectorAll('input, textarea')].map((x) => x.value),
        ...[...m.querySelectorAll('select')].map((x) => (x.selectedOptions[0] || {}).text)];
      if (!testi.some((x) => fold(x).includes(fold(pagina.record)))) throw new Error('the open pop-up is not «' + pagina.record + '»');
    }
    return m;
  }
  const pausa = (ms) => new Promise((r) => setTimeout(r, ms));
  const SALTA = /^(hidden|file|password|submit|button|reset|image)$/;
  const caselle = () => [...root().querySelectorAll('input, select, textarea')].filter((e) => !SALTA.test(e.type || ''));
  const editore = (el) => !!(el.nextElementSibling && el.nextElementSibling.classList.contains('note-editor'));
  // Editors built on a div (the PdM Motivazione, the percorso's Aggiornamento texts): the crawl names
  // them by the div's id (k richtext); the text goes to a hidden input the page fills from the editor.
  const editoriDiv = () => [...root().querySelectorAll('.note-editor')].map((ed) => ed.previousElementSibling)
    .filter((p) => p && !(p.tagName === 'TEXTAREA' && p.name) && !p.closest('li.riga-voce'));
  // (its label as the crawl reads it: from the editor built after it)
  const identitaDi = (el) => (editore(el) && (el.tagName === 'DIV' || (el.tagName === 'TEXTAREA' && !el.name))
    ? { n: el.id || el.getAttribute('name') || '', k: 'richtext', l: S.identita(el.nextElementSibling).l } : S.identita(el));

  // ---- naming a box ---------------------------------------------------------------------------
  const CHIAVI = ['n', 'id', 'k', 'l', 'v', 'riga', 'mod', 'voce'];
  // A field's title: the nearest .titolo-campo / legend / heading above the box (the portal writes
  // «* Stato di attuazione», «Attività svolta in rete» … before the boxes they ask about).
  const TITOLI = '.titolo-campo, legend, h3, h4, h5, .control-label';
  function titoloDi(el) {
    let best = null;
    for (const h of root().querySelectorAll(TITOLI)) {
      if (h.contains(el)) continue;
      if (h.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING) best = h; else break;
    }
    return best ? t(best.textContent) : '';
  }
  // 'coppia': a RAV pair's tick, inside div.divCoppia#coppiaPT-<area>-<pair> (Ampliamento, PdM
  // percorso), or inside a div.divCoppia with no id after the hidden …rows[j].numPrtTrg holding the
  // pair (the scheda attività): every pair's box has the same name and label.
  function numeroCoppia(el) {
    const c = el.closest('.divCoppia');
    if (!c) return null;
    if (c.id) { const m = c.id.match(/-(\d+)$/); return m ? m[1] : null; }
    const h = /\.checked$/.test(el.name || '') ? document.getElementsByName(el.name.replace(/\.checked$/, '.numPrtTrg')) : [];
    return h.length === 1 ? h[0].value : null;
  }
  // 'accanto': "suffix=value", the box
  // whose nearest surrounding block holds one input named …suffix, with that value (a PNRR row's
  // numPgtIstSco). Several, joined by '&' ("groupCod=03&codTip=01"): each must hold, for rows whose
  // boxes share a name and a label and differ only by the codes beside them (Inclusione's risorse
  // interne, a Formazione activity's unlabelled «Altro»). 'f~': its form's action contains these
  // words (one form per plesso).
  function accantoUno(el, spec) {
    const i = spec.indexOf('=');
    const suf = spec.slice(0, i), val = spec.slice(i + 1);
    for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) {
      const hs = [...a.querySelectorAll('input')].filter((x) => (x.name || '').endsWith(suf));
      if (hs.length) return hs.length === 1 && hs[0].value === val;
    }
    return false;
  }
  const accanto = (el, spec) => String(spec).split('&').every((s) => accantoUno(el, s));
  // 'g~': the group heading above the box contains these words (the crawl's g: the last h1-h5,
  // legend, .panel-title or .titolo-sezione before it), for rows whose boxes share a label
  const GRUPPI = 'h1, h2, h3, h4, h5, legend, .panel-title, .titolo-sezione';
  function gruppoDi(el) {
    let best = '';
    for (const h of root().querySelectorAll(GRUPPI)) {
      if (h.contains(el)) continue;
      if (!(h.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING)) break;
      if (t(h.textContent)) best = t(h.textContent);
    }
    return best;
  }
  function combacia(el, id, campo) {
    if (campo['g~'] !== undefined && !fold(gruppoDi(el)).includes(fold(campo['g~']))) return false;
    if (campo.coppia !== undefined && String(numeroCoppia(el)) !== String(campo.coppia)) return false;
    if (campo.accanto !== undefined && !accanto(el, campo.accanto)) return false;
    if (campo['f~'] !== undefined && !(el.form && fold(el.form.getAttribute('action')).includes(fold(campo['f~'])))) return false;
    // 'l~': the label contains these words, folded; 'q~': so does the field's title above it. For a
    // form only the Guida Operativa shows (the scheda attività): named by its words, not its names.
    if (campo['l~'] !== undefined && !fold(id.l).includes(fold(campo['l~']))) return false;
    if (campo['q~'] !== undefined && !fold(titoloDi(el)).includes(fold(campo['q~']))) return false;
    return CHIAVI.every((k) => campo[k] === undefined || t(String(id[k] ?? '')) === t(String(campo[k])));
  }
  function trova(campo) {
    return [...caselle(), ...editoriDiv()].filter((el) => combacia(el, identitaDi(el), campo));
  }
  C.trova = (campo) => trova(campo).map((el) => identitaDi(el));

  // ---- setting and reading --------------------------------------------------------------------
  function evento(el, tipo) {
    if (window.jQuery) window.jQuery(el).trigger(tipo);
    else el.dispatchEvent(new Event(tipo, { bubbles: true }));
  }
  function opzione(el, valore) {
    const w = fold(valore);
    return [...el.options].find((o) => fold(o.text) === w) || [...el.options].find((o) => o.value === String(valore));
  }
  // A paragraph or line break counts as a space: the portal saves «</p><p>» as «</p> \n<p>»
  function testoHtml(html) {
    const d = document.createElement('div');
    d.innerHTML = String(html || '').replace(/<\/(p|div|li|h[1-6])>|<br\s*\/?>/gi, '$& ');
    return t(d.textContent);
  }

  // A month picker (the PdM attività's Tempistica: read-only, jQuery UI datepicker 'MM yy'): set
  // through the picker, then the hidden dd/mm/yyyy beside it, as the page's onClose does.
  const MESI = ['gennaio', 'febbraio', 'marzo', 'aprile', 'maggio', 'giugno', 'luglio', 'agosto', 'settembre',
    'ottobre', 'novembre', 'dicembre'];
  function mese(el, valore) {
    const m = fold(valore).match(/^([a-z]+) (\d{4})$/);
    const i = m ? MESI.indexOf(m[1]) : -1;
    if (i < 0) throw new Error('«' + valore + '» is not «mese anno»');
    if (!window.jQuery || !window.jQuery.fn.datepicker) throw new Error('no datepicker on the page');
    const d = new Date(+m[2], i, 1);
    try { window.jQuery(el).datepicker('setDate', d); } catch (e) {}
    // the picker writes «Giugno 2027» (its monthNames); if it didn't, write what it would
    if (fold(el.value) !== fold(valore)) el.value = MESI[i].charAt(0).toUpperCase() + MESI[i].slice(1) + ' ' + m[2];
    const hid = document.getElementById('hid' + el.id.charAt(0).toUpperCase() + el.id.slice(1));
    if (!hid) throw new Error('no hidden date beside ' + el.id);
    hid.value = '01/' + String(i + 1).padStart(2, '0') + '/' + m[2];
    evento(el, 'change');
  }

  // aggiungi: the plan's words at the end of the box's present text; sostituisci: its words `da`
  // replaced. Both leave the box alone when it already reads as wanted (a second run adds nothing).
  const presente = (el) => (editore(el) && window.jQuery ? testoHtml(window.jQuery(el).summernote('code')) : t(el.value));
  // Words compared as a reader sees them: curly and straight apostrophes and quotes alike
  const norma = (s) => fold(s).replace(/[\u2018\u2019\u0060\u00b4]/g, "'").replace(/[\u201c\u201d\u00ab\u00bb]/g, '"');
  const fatto = (el, p) => {
    const ora = norma(presente(el));
    return p.fa === 'aggiungi' ? ora.includes(norma(testoHtml(p.valore)))
      : ora.includes(norma(p.valore)) && !ora.includes(norma(p.da));
  };
  // `da` found in the box's text (or the editor's html) as written, or else word by word, with any
  // spaces, line breaks, &nbsp; or inline tags between the words and any apostrophe or quote: the
  // guide quotes the words as the printed PTOF shows them, not as the editor stores them.
  const APOS = "(?:'|\u2018|\u2019|&#39;|&#x27;|&rsquo;|&lsquo;)";
  const QUOT = '(?:"|\u201c|\u201d|\u00ab|\u00bb|&quot;|&laquo;|&raquo;|&ldquo;|&rdquo;)';
  function trovaDa(testo, da) {
    if (testo.includes(da)) return da;
    const parole = t(da).split(' ').map((w) => [...w].map((c) => (/['\u2018\u2019]/.test(c) ? APOS
      : /["\u201c\u201d\u00ab\u00bb]/.test(c) ? QUOT : c.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))).join(''));
    const re = new RegExp(parole.join('(?:\\s|&nbsp;|<\\/?(?:span|b|i|em|strong|u|font)[^>]*>)+'));
    const m = testo.match(re);
    return m ? m[0] : null;
  }
  function ritocca(el, p) {
    if (el.disabled || el.readOnly) throw new Error('box disabled or read-only');
    if (fatto(el, p)) return;
    if (editore(el)) {
      const $el = window.jQuery(el);
      let code = $el.summernote('code');
      if (p.fa === 'aggiungi') code += /^\s*</.test(p.valore) ? p.valore : '<p>' + p.valore.replace(/&/g, '&amp;').replace(/</g, '&lt;') + '</p>';
      else {
        const da = trovaDa(code, p.da);
        if (!da) throw new Error('«' + p.da + '» is not in the text');
        code = code.split(da).join(p.valore);
      }
      $el.summernote('code', code);
      evento(el, 'summernote.change');
      if (el.tagName === 'TEXTAREA') el.value = $el.summernote('code');
      const campo = el.dataset && el.dataset.campo && document.getElementById(el.dataset.campo);
      if (campo) campo.value = $el.summernote('code');
      return;
    }
    let v = el.value;
    if (p.fa === 'aggiungi') {
      const base = v.replace(/\s+$/, '');
      v = !base ? p.valore : base + (/[.;:!?]$/.test(base) ? ' ' : ', ') + p.valore;
    } else {
      const da = trovaDa(v, p.da);
      if (!da) throw new Error('«' + p.da + '» is not in the text');
      v = v.split(da).join(p.valore);
    }
    if (el.maxLength > 0 && v.length > el.maxLength) throw new Error(v.length + ' characters, the box holds ' + el.maxLength);
    el.value = v;
    evento(el, 'input');
    evento(el, 'change');
  }

  function imposta(el, p) {
    if (el.disabled) throw new Error('box disabled');
    if (p.fa === 'spunta') {
      if (el.type !== 'checkbox') throw new Error('spunta on a ' + el.type);
      if (el.checked !== !!p.valore) el.click();
      return;
    }
    if (p.fa === 'scegli') {
      if (el.type === 'radio') { if (!el.checked) el.click(); return; }
      if (el.tagName !== 'SELECT') throw new Error('scegli on a ' + el.tagName.toLowerCase());
      const o = opzione(el, p.valore);
      if (!o) throw new Error('no option «' + p.valore + '» (' + [...el.options].map((x) => t(x.text)).join(' | ') + ')');
      if (el.value !== o.value) { el.value = o.value; evento(el, 'change'); }
      return;
    }
    if (p.fa === 'html') {
      if (!editore(el)) throw new Error('html on a box with no editor');
      if (!window.jQuery || !window.jQuery.fn.summernote) throw new Error('no Summernote on the page');
      const $el = window.jQuery(el);
      $el.summernote('code', p.valore);
      evento(el, 'summernote.change');
      const code = $el.summernote('code');
      if (el.tagName === 'TEXTAREA') el.value = code;
      // a div editor's hidden input: the page copies it on change or on Salva; if it names it, do as it does
      const campo = el.dataset && el.dataset.campo && document.getElementById(el.dataset.campo);
      if (campo && testoHtml(campo.value) !== testoHtml(code)) campo.value = code;
      return;
    }
    if (p.fa === 'aggiungi' || p.fa === 'sostituisci') return ritocca(el, p);
    if (p.fa === 'testo') {
      if (editore(el)) throw new Error('testo on an editor: the plan must say html');
      if (el.readOnly && el.classList.contains('hasDatepicker')) return mese(el, p.valore);
      if (el.readOnly) throw new Error('box read-only');
      el.value = p.valore;
      evento(el, 'input');
      evento(el, 'change');
      return;
    }
    throw new Error('unknown fa ' + p.fa);
  }

  function leggi(el, p) {
    if (p.fa === 'aggiungi' || p.fa === 'sostituisci') return fatto(el, p);
    if (p.fa === 'spunta') return el.checked;
    if (p.fa === 'scegli') {
      if (el.type === 'radio') return el.checked;
      const o = el.options[el.selectedIndex];
      return o ? t(o.text) : '';
    }
    if (p.fa === 'html') return testoHtml(window.jQuery && editore(el) ? window.jQuery(el).summernote('code') : el.value);
    return el.value;
  }
  function atteso(p) {
    if (p.fa === 'aggiungi' || p.fa === 'sostituisci') return true;
    if (p.fa === 'spunta') return !!p.valore;
    if (p.fa === 'scegli') return p.campo.v !== undefined ? true : t(p.valore);
    if (p.fa === 'html') return testoHtml(p.valore);
    return p.valore;
  }
  function uguale(a, b, p) {
    if (p.fa === 'testo' && typeof a === 'string') return fold(a) === fold(b);   // «Giugno 2027» for «giugno 2027»
    if (p.fa === 'scegli' && typeof a === 'string') return fold(a) === fold(b) || a === String(p.valore);
    if (typeof a === 'string') return t(a) === t(b);
    return a === b;
  }

  // ---- rimuovi: a PdM obiettivo the plan names (the one deletion the rules allow) ---------------
  // Rows of the percorso's obiettivi: a tr holding desObiUtente, still shown and not eliminated.
  const righeObiettivo = (parole) => [...root().querySelectorAll('tr')].filter((tr) => {
    const d = tr.querySelector('input[name$="desObiUtente"]');
    const el = tr.querySelector('input[name$="flagIsEliminato"]');
    return d && fold(d.value).includes(fold(parole)) && tr.style.display !== 'none' && (!el || el.value !== 'true');
  });
  async function rimuovi(p) {
    const rr = righeObiettivo(p.riga);
    if (rr.length !== 1) throw new Error(rr.length + ' obiettivi rows contain «' + p.riga + '»');
    const a = rr[0].querySelector('a.eliminaObiettivo');
    if (!a) throw new Error('row «' + p.riga + '» has no trash link');
    a.setAttribute('data-sidi-rimuovi', '1');
    S.allow('rimuovi');
    try {
      a.click();
      await pausa(500);
      const ok = document.querySelector('#modalConfirmRegister .btnConferma');
      if (!ok || !ok.getClientRects().length) throw new Error('no «Conferma cancellazione» modal');
      ok.click();
      await pausa(400);
    } finally { S.allowed.rimuovi = false; S.allowed.rimuoviConferma = false; a.removeAttribute('data-sidi-rimuovi'); }
    if (righeObiettivo(p.riga).length) throw new Error('row «' + p.riga + '» still there after Elimina');
  }

  // ---- obiettivo: a new PdM obiettivo di processo the plan names --------------------------------
  // An area's list (#collapse-<codarearav>), and its rows with the same words: letters and digits
  // only, so «flessibilita'» is «flessibilità» and a missing «)» or «.» does not matter.
  const chiaveObiettivo = (s) => fold(s).replace(/[^a-z0-9]/g, '');
  const elencoArea = (area) => root().querySelector('#collapse-' + CSS.escape(String(area)) + ' .elenco-obiettivi');
  const righeArea = (area, testo) => {
    const tb = elencoArea(area);
    return tb ? [...tb.querySelectorAll('tr')].filter((tr) => {
      const d = tr.querySelector('input[name$="desObiUtente"]');
      const el = tr.querySelector('input[name$="flagIsEliminato"]');
      return d && chiaveObiettivo(d.value) === chiaveObiettivo(testo) && tr.style.display !== 'none' && (!el || el.value !== 'true');
    }) : [];
  };
  // linked to the percorso: a hidden flgChecked=S (with a trash), or a ticked RAV box
  const collegata = (tr) => [...tr.querySelectorAll('input[name$="flgChecked"]')]
    .some((c) => (c.type === 'hidden' ? c.value === 'S' : c.checked));
  async function aggiungiObiettivo(p) {
    const tb = elencoArea(p.area);
    if (!tb) throw new Error('no obiettivi area ' + p.area + ' on the page');
    const gia = righeArea(p.area, p.valore);
    if (gia.some(collegata)) return;
    const box = gia.map((tr) => tr.querySelector('input[type=checkbox][name$="flgChecked"]')).find(Boolean);
    if (box) { box.click(); await pausa(80); if (!box.checked) throw new Error('area ' + p.area + ': the RAV box did not tick'); return; }
    const b = tb.closest('.panel-body') && tb.closest('.panel-body').querySelector('button.btn-modifica-obiettivo[data-obiettiviravindex="-1"]');
    if (!b) throw new Error('area ' + p.area + ' has no «Aggiungi nuovo obiettivo di processo»');
    b.setAttribute('data-sidi-obiettivo', '1');
    S.allow('obiettivo');
    try {
      b.click();
      await pausa(500);
      const m = document.querySelector('#modalConfirmRegister');
      const ta = m && m.querySelector('.descrizioneObjeUte');
      if (!ta || !m.getClientRects().length) throw new Error('no «Piano di miglioramento» pop-up with the obiettivo box');
      ta.value = p.valore;
      evento(ta, 'input'); evento(ta, 'change');
      const ok = m.querySelector('.btnConferma');
      if (!ok) throw new Error('the pop-up has no Conferma');
      ok.click();
      await pausa(500);
    } finally { S.allowed.obiettivo = false; S.allowed.obiettivoConferma = false; b.removeAttribute('data-sidi-obiettivo'); }
    if (!righeArea(p.area, p.valore).some(collegata)) throw new Error('area ' + p.area + ': the new obiettivo is not in the list after Conferma');
  }

  function rilettura(pagina) {
    const diversi = [];
    (pagina.passi || []).forEach((p, i) => {
      if (p.fa === 'voce') { diversi.push(...diversiVoce(p, i)); return; }
      if (p.fa === 'rimuovi') { if (righeObiettivo(p.riga).length) diversi.push({ passo: i, rimuovi: p.riga, ancora: true }); return; }
      if (p.fa === 'obiettivo') {
        const n = righeArea(p.area, p.valore).filter(collegata).length;
        if (n !== 1) diversi.push({ passo: i, obiettivo: p.valore.slice(0, 80), area: p.area, collegati: n });
        return;
      }
      const els = trova(p.campo);
      if (els.length !== 1) { diversi.push({ passo: i, campo: p.campo, trovati: els.length }); return; }
      const ora = leggi(els[0], p);
      const vuoi = els[0].type === 'radio' ? true : atteso(p);   // a radio named by its label or value: checked
      if (!uguale(ora, vuoi, p)) diversi.push({ passo: i, campo: p.campo, letto: String(ora).slice(0, 120), atteso: String(vuoi).slice(0, 120) });
    });
    return diversi;
  }

  // ---- a checklist voce -----------------------------------------------------------------------
  const rigaVoce = (k) => root().querySelector('li.riga-voce[data-k="' + CSS.escape(k) + '"]');
  async function impostaVoce(p) {
    const li = rigaVoce(p.voce);
    if (!li) throw new Error('no voce ' + p.voce);
    const chk = li.querySelector('input.chk-voce');
    if (!chk) throw new Error('voce ' + p.voce + ' has no tick');
    if (chk.disabled) throw new Error('voce ' + p.voce + ': tick disabled');
    if (chk.checked !== !!p.spunta) { chk.click(); await pausa(p.attesa || 80); }
    if (!p.spunta) return;
    if (p.stato !== undefined && p.stato !== null) {
      const sel = li.querySelector('select.sta-voce');
      if (!sel) throw new Error('voce ' + p.voce + ' has no Stato');
      if (sel.disabled) throw new Error('voce ' + p.voce + ': Stato still disabled after the tick');
      const o = opzione(sel, p.stato);
      if (!o) throw new Error('voce ' + p.voce + ': no Stato «' + p.stato + '»');
      if (sel.value !== o.value) { sel.value = o.value; evento(sel, 'change'); }
    }
    if (p.approfondimento !== undefined && p.approfondimento !== null) {
      const ed = li.querySelector('.summernote-voce');
      const hid = li.querySelector('input[name^="apr_"]');
      if (!ed || !hid) throw new Error('voce ' + p.voce + ' has no Approfondimento');
      if (hid.disabled) throw new Error('voce ' + p.voce + ': Approfondimento still disabled after the tick');
      if (!window.jQuery || !window.jQuery.fn.summernote) throw new Error('no Summernote on the page');
      window.jQuery(ed).summernote('code', p.approfondimento);
      evento(ed, 'summernote.change');
      // the page's own callback copies the editor into the hidden input; if it didn't, do as it does
      if (testoHtml(hid.value) !== testoHtml(p.approfondimento)) hid.value = window.jQuery(ed).summernote('code');
    }
  }
  function leggiVoce(p) {
    const li = rigaVoce(p.voce);
    if (!li) return { trovata: false };
    const sel = li.querySelector('select.sta-voce');
    const hid = li.querySelector('input[name^="apr_"]');
    const o = sel && sel.options[sel.selectedIndex];
    return { spunta: !!(li.querySelector('input.chk-voce') || {}).checked, stato: o && o.value ? t(o.text) : '',
      approfondimento: hid ? testoHtml(hid.value) : '' };
  }
  function diversiVoce(p, i) {
    const ora = leggiVoce(p);
    if (ora.trovata === false) return [{ passo: i, voce: p.voce, trovati: 0 }];
    const out = [];
    if (ora.spunta !== !!p.spunta) out.push({ passo: i, voce: p.voce, parte: 'spunta', letto: ora.spunta, atteso: !!p.spunta });
    if (p.spunta && p.stato != null && fold(ora.stato) !== fold(p.stato)) out.push({ passo: i, voce: p.voce, parte: 'stato', letto: ora.stato, atteso: p.stato });
    if (p.spunta && p.approfondimento != null && ora.approfondimento !== testoHtml(p.approfondimento)) {
      out.push({ passo: i, voce: p.voce, parte: 'approfondimento', letto: ora.approfondimento.slice(0, 120), atteso: testoHtml(p.approfondimento).slice(0, 120) });
    }
    return out;
  }

  // ---- the page -------------------------------------------------------------------------------
  C.applica = async (pagina) => {
    if (/Sessione scaduta/.test(document.title)) return (C.ultimo = { ok: false, errore: 'Sessione scaduta: see sidi.js' });
    const prima = S.blocked.length;
    const out = { chiave: pagina.chiave, ok: false, fatti: 0, diversi: [], bloccati: [] };
    const passi = pagina.passi || [];
    C.modale = !!pagina.modale;
    if (pagina.modale) {
      try { ambito = nelModale(pagina); } catch (err) { return (C.ultimo = { chiave: pagina.chiave, ok: false, errore: String(err.message || err) }); }
    }
    try {
    for (let i = 0; i < passi.length; i++) {
      const p = passi[i];
      if (p.fa === 'voce' || p.fa === 'rimuovi' || p.fa === 'obiettivo') {
        try { await (p.fa === 'voce' ? impostaVoce(p) : p.fa === 'rimuovi' ? rimuovi(p) : aggiungiObiettivo(p)); } catch (err) { out.errore = String(err.message || err); out.passo = i; break; }
        out.fatti++;
        continue;
      }
      const els = trova(p.campo);
      if (els.length !== 1) {
        out.errore = (els.length ? els.length + ' boxes' : 'no box') + ' named ' + JSON.stringify(p.campo);
        out.passo = i;
        break;
      }
      try { imposta(els[0], p); } catch (err) { out.errore = String(err.message || err); out.passo = i; break; }
      out.fatti++;
      await pausa(p.attesa || 40);
    }
    out.bloccati = S.blocked.slice(prima).map((b) => b.why + ' ' + b.what.slice(0, 100));
    if (!out.errore) out.diversi = rilettura(pagina);
    } finally { ambito = null; }
    out.ok = !out.errore && !out.diversi.length && !out.bloccati.length;
    out.url = location.pathname;
    C.ultimo = out;
    C.pronta = out.ok ? pagina.chiave : null;
    C.pubblicabile = out.ok && pagina.chiusura === 'pubblica';
    return out;
  };

  C.rileggi = (pagina) => {
    let diversi;
    try {
      if (pagina.modale) ambito = nelModale(pagina);
      diversi = rilettura(pagina);
    } catch (err) { return (C.ultimo = { chiave: pagina.chiave, ok: false, errore: String(err.message || err), rilettura: true }); }
    finally { ambito = null; }
    return (C.ultimo = { chiave: pagina.chiave, ok: !diversi.length, diversi, rilettura: true });
  };

  const SALVA = '#btn-salva, #but-salva, .btn-salva, button, input[type=button], input[type=submit], a.btn';
  const bottoniSalva = () => (C.modale ? [...((modaleAperta() || document.createElement('div')).querySelectorAll('.btnConferma'))]
    : [...root().querySelectorAll(SALVA)].filter((b) => !b.closest('.modal')))
    .filter((b) => /^salva$/i.test(t(b.textContent || b.value)));
  C.bottoneSalva = () => { const b = bottoniSalva()[0]; return b ? (b.id || t(b.textContent || b.value)) : null; };

  function messaggi() {
    const out = [];
    for (const m of document.querySelectorAll('.modal.in, .modal.show, .alert-danger, .alert-warning, .has-error .help-block, .error, .invalid-feedback')) {
      if (m.getClientRects().length && t(m.textContent)) out.push(t(m.textContent).slice(0, 200));
    }
    return [...new Set(out)];
  }

  // ---- the drift gate: the page's form against the catalogue's, before any filling ---------------
  // catalogo.impronte()'s fp, in the page (same parts, same order, same FNV-1a): the Ministry's form
  // only (names, kinds, labels, limits, options, voci, actions); what the school wrote is state.
  const DATI = new Set(['retiCollegate', 'percorsiCollegati', 'pubblicato', 'flgPubGrfStuInd', 'flgPubGrfClaInd', 'selectedVal',
    'cdcSel', 'risorseMateriali[].listaAttrezzature[].flagHasScuola', 'listaAree[].obiettiviRav[].flgChecked']);
  const RIGHE_DATI = new Set(['listaAreePriorita[].prioritaRows[].flagHasPercorso', 'prioritaStrategiche.aree[].rows[].checked',
    'lineeInvestimento[].listaProgetti[].flagHasScuola', 'attivitaList[].checked', 'periodo[].checked', 'lista[].checked']);
  const AREE_PROCESSO = ['Curricolo, progettazione e valutazione', 'Ambiente di apprendimento', 'Inclusione e differenziazione',
    'Continuità e orientamento', 'Orientamento strategico e organizzazione della scuola',
    'Integrazione con il territorio e rapporti con le famiglie', 'Sviluppo e valorizzazione delle risorse umane'];
  const AZIONI_DATI = { 'scelte-strategiche/04/percorso': AREE_PROCESSO };
  const py = (x) => (x === undefined ? '' : x === null ? 'None' : x === true ? 'True' : x === false ? 'False' : String(x));
  function fnv(str) {
    let h = 0xcbf29ce484222325n;
    for (let i = 0; i < str.length; i++) h = ((h ^ BigInt(str.charCodeAt(i))) * 0x100000001b3n) & 0xffffffffffffffffn;
    return h.toString(16).padStart(16, '0');
  }
  const azioneT = (x) => (x || '').replace(/[0-9]+/g, '#').slice(0, 30);
  C.impronta = (rec) => {
    const s = new Set();
    for (const f of rec.campi || []) {
      const n = f.n || '';
      if (!DATI.has(n)) s.add([n, f.k || '', f.l || '', f.req ? '*' : '', py(f.max), py(f.v), (f.opt || []).join('/'), py(f.mod)].join('|'));
      if (f.righe && f.righe.length && !(DATI.has(n) || RIGHE_DATI.has(n))) s.add(n + '|righe|' + f.righe.join('/'));
    }
    for (const v of rec.voci || []) {
      const last = v.k.split('|').pop();
      if (last === '' || last === '1') s.add([v.k, v.l || '', py(v.tipo)].join('|'));
    }
    s.add((rec.statiVoce || []).join('/'));
    const dati = AZIONI_DATI[(rec.key || '').split('#')[0]];
    for (const a of rec.azioni || []) {
      if (a.d === 'attivita' && (a.t === 'Modifica' || a.t === 'Elimina')) continue;
      if (!a.d && dati && dati.some((x) => (a.t || '').startsWith(x))) continue;
      s.add([azioneT(a.t), a.d || '', a.path || '', a.href || ''].join('|'));
    }
    return fnv([...s].sort().join('\n'));
  };
  // Crawl this page as the catalogue did and compare: {uguale, fp, atteso}. Before every page of the
  // run; a page that differs is not filled (the Ministry changed the form: re-map first).
  C.deriva = async (key, atteso) => {
    await S.crawl(key);
    const fp = C.impronta(S.catalogo(key));
    return (C.ultimo = { chiave: key, uguale: fp === atteso, fp, atteso });
  };

  // ---- the scheda attività (a new record) -----------------------------------------------------
  const CONFERMA = /^Le altre modifiche non salvate di questa pagina andranno perse\. Continuare\?$/;
  C.apriScheda = async (voce, titolo) => {
    const li = [...root().querySelectorAll('li.riga-voce')].find((x) => x.dataset.k === voce);
    if (!li) return (C.ultimo = { aperta: false, errore: 'no voce ' + voce });
    // A scheda the voce already lists under this title (saved by an earlier run, or before a
    // read-back) opens through its pencil: never a second one with the same title.
    const righe = titolo ? [...li.querySelectorAll('tr[data-attivita]')]
      .filter((tr) => fold((tr.querySelector('.titolo-attivita') || tr.cells[0] || {}).textContent) === fold(titolo)) : [];
    if (righe.length > 1) return (C.ultimo = { aperta: false, errore: righe.length + ' activities titled «' + titolo + '» under ' + voce });
    const id = righe.length ? righe[0].dataset.attivita : '0';
    const box = li.querySelector('input.chk-voce');
    if (id === '0' && box && !box.checked) { box.click(); await pausa(150); }
    const bs = [...li.querySelectorAll('.apri-attivita[data-attivita="' + id + '"]')];
    if (bs.length !== 1) return (C.ultimo = { aperta: false, errore: bs.length + (id === '0' ? ' «Aggiungi attività»' : ' pencils of activity ' + id) + ' under ' + voce
      + ((li.querySelector('.avviso-salva') || {}).textContent ? ': ' + t(li.querySelector('.avviso-salva').textContent) : '') });
    const prima = S.blocked.length;
    const confirmPagina = window.confirm;
    window.confirm = (m) => CONFERMA.test(t(m));   // only the page's own «modifiche non salvate» question
    S.allow('aggiungi');
    if (id !== '0') S.allowed.aggiungi = id;
    try { if (window.jQuery) window.jQuery(bs[0]).trigger('click'); else bs[0].click(); }
    finally { window.confirm = confirmPagina; }
    await pausa(100);
    const usato = !S.allowed.aggiungi;
    S.allowed.aggiungi = false;
    const bloccati = S.blocked.slice(prima).map((x) => x.why + ' ' + x.what.slice(0, 100));
    return (C.ultimo = { aperta: usato && !bloccati.length, voce, esistente: id !== '0' ? id : null, bloccati });
  };

  // A new record of a list (the plan's `nuovo`: the data attribute of its Aggiungi, e.g. 'percorso'):
  // the one element with data-<attr>="0", clicked with the guard armed for exactly that.
  const dataSel = (k, v) => '[data-' + k.replace(/[A-Z]/g, (c) => '-' + c.toLowerCase()) + '="' + v + '"]';
  // The saved rows of a list whose title is the new record's (the plan's `ritrova`: {link, titolo,
  // dati?}): link is the saved row's pencil, a data attribute ('progrete': not 0) or a class
  // ('.btn-dettaglio-pfpd'); the title is the row's first cell. Each with the SIDI.open value that
  // opens it: the data attribute's, the class link's hidden item, its {cod, prg}, or its place ('#n').
  const camel = (k) => k.replace(/-([a-z])/g, (m, c) => c.toUpperCase());
  const stessoTitolo = (cella, titolo) => {
    const a = fold(cella), b = fold(titolo);
    const corto = a.replace(/\s*(\.\.\.|…)$/, '');
    return a === b || (corto !== a && corto.length >= 10 && b.startsWith(corto));   // a list that cuts a long title
  };
  C.ritrova = (r) => {
    const classe = r.link.startsWith('.');
    const links = classe ? [...document.querySelectorAll('a' + r.link)]
      : [...document.querySelectorAll('a[data-' + r.link + ']')].filter((a) => a.dataset[camel(r.link)] !== '0');
    const out = [];
    links.forEach((a, i) => {
      if (r.dati && !Object.entries(r.dati).every(([k, v]) => a.dataset[k] === String(v))) return;
      const tr = a.closest('tr');
      const cella = tr && tr.cells[0] ? (tr.cells[0].innerText || tr.cells[0].textContent) : '';
      if (!stessoTitolo(cella, r.titolo)) return;
      const item = a.querySelector('input[name=item]');
      const valore = !classe ? a.dataset[camel(r.link)] : item ? item.value
        : a.dataset.cod !== undefined && a.dataset.prg !== undefined ? { cod: a.dataset.cod, prg: a.dataset.prg } : '#' + (i + 1);
      out.push({ titolo: t(cella), valore });
    });
    return out;
  };

  // attr: the data attribute of the list's Aggiungi (data-<attr>="0"), {cod: '005', prg: '0'}, or
  // the class of an «Aggiungi …» button with no data attribute ('.btn-add-servizio-offerto').
  // ritrova (the plan's): if the list already has a saved row with this title (an earlier run, or
  // the read-back after Salva), that row is opened instead (SIDI.open): never a second record.
  // {soloEsistente: true} (the read-back): never the blank form; not on the list is an error.
  C.apriNuovo = async (attr, ritrova, opts = {}) => {
    if (ritrova && ritrova.titolo) {
      const trovati = C.ritrova(ritrova);
      if (trovati.length > 1) return (C.ultimo = { aperta: false, errore: trovati.length + ' saved rows titled «' + ritrova.titolo + '»: stop, tell the maintainer' });
      if (trovati.length === 1) {
        const v = trovati[0].valore;
        const r = S.open(ritrova.link, v);   // the saved row's pencil, through the guard like any record
        return (C.ultimo = { aperta: /^opening/.test(String(r)), esistente: v, errore: /^opening/.test(String(r)) ? undefined : r });
      }
      if (opts.soloEsistente) return (C.ultimo = { aperta: false, esistente: null, errore: 'no saved row titled «' + ritrova.titolo + '» on the list: the Salva did not land' });
    } else if (opts.soloEsistente) return (C.ultimo = { aperta: false, esistente: null, errore: 'no ritrova: a new record can\'t be found again' });
    const sel = typeof attr !== 'string' ? Object.entries(attr).map(([k, v]) => dataSel(k, v)).join('')
      : attr.startsWith('.') ? attr : dataSel(attr, '0');
    const els = [...root().querySelectorAll(sel)].filter((e) => e.matches('a, button, input[type=button]'));
    if (els.length !== 1) return (C.ultimo = { aperta: false, errore: els.length + ' new-record links ' + sel });
    const prima = S.blocked.length;
    S.nuovo = attr;
    S.allow('nuovo');
    try { if (window.jQuery) window.jQuery(els[0]).trigger('click'); else els[0].click(); } finally { await pausa(100); }
    // Bootstrap shows a pop-up once its backdrop has faded in (about 150 ms)
    for (let i = 0; i < 10 && S.allowed.nuovo && !modaleAperta() && document.querySelector('.modal-backdrop'); i++) await pausa(100);
    const usato = !S.allowed.nuovo;
    S.allowed.nuovo = false; S.nuovo = null;
    const bloccati = S.blocked.slice(prima).map((x) => x.why + ' ' + x.what.slice(0, 100));
    // a pop-up row's Aggiungi runs its jQuery handler with no native click (jQuery never follows a
    // link): the guard sees nothing and the allow stays unspent, but the pop-up is open
    return (C.ultimo = { aperta: (usato || !!modaleAperta()) && !bloccati.length, attr, esistente: null, bloccati });
  };

  C.scheda = () => {
    const banda = document.querySelector('.alert-warning, .bg-warning, .fascia-voce, .panel-warning .panel-heading');
    const etichette = [...new Set(caselle().map((el) => t(S.identita(el).l)).filter(Boolean))];
    const titoli = [...new Set(caselle().map(titoloDi).filter(Boolean))];
    return { url: location.pathname, voce: banda ? t(banda.textContent).slice(0, 200) : '', titoli, etichette,
      salva: bottoniSalva().length };
  };

  // ---- which plan: checked on the PTOF home before anything is saved ------------------------------
  // The drift gate compares a page's form, not which plan it belongs to: another year's plan, or one
  // already published, would pass it. So on the home (Gestisci piano shows no anno) the run
  // compares «Triennio di riferimento … Anno di Aggiornamento … Stato …» with the plan's `ptof`; a
  // real Salva or Pubblica refuses until that passed in this tab (sessionStorage: it survives page
  // loads and a new sign-in in the same tab, not a new tab).
  const CONTROLLATO = 'ptofPianoControllato';
  const anni = (s) => (t(s).match(/\d{4}/g) || []).join('-');
  C.controllaPiano = (atteso) => {
    try { sessionStorage.removeItem(CONTROLLATO); } catch (e) {}
    if (!atteso || !atteso.triennio || !atteso.anno) return (C.ultimo = { ok: false, errore: "pass the plan's ptof: {triennio, anno}" });
    const h = S.home();
    if (!h.triennio && !h.anno) return (C.ultimo = { ok: false, errore: 'no «Triennio di riferimento» here: SIDI.go("home"), the loader, then again' });
    const diversi = [];
    if (anni(h.triennio) !== anni(atteso.triennio)) diversi.push('triennio ' + (h.triennio || '?') + ', the plan is for ' + atteso.triennio);
    if (t(h.anno) !== t(atteso.anno)) diversi.push('anno ' + (h.anno || '?') + ', the plan is for ' + atteso.anno);
    if (!/^IN LAVORAZIONE$/i.test(t(h.stato))) diversi.push('stato ' + (h.stato || '?') + ', not IN LAVORAZIONE');
    const out = { ok: !diversi.length, triennio: h.triennio, anno: h.anno, stato: h.stato, versione: h.versione };
    if (diversi.length) out.diversi = diversi;
    else try { sessionStorage.setItem(CONTROLLATO, JSON.stringify({ triennio: h.triennio, anno: h.anno })); } catch (e) {}
    return (C.ultimo = out);
  };
  const pianoControllato = () => { try { return !!sessionStorage.getItem(CONTROLLATO); } catch (e) { return false; } };
  // The preview the user read: Pubblica refuses until one was downloaded in this tab after the last Salva
  // (sidi.js clears it as it lets a save through: the preview no longer shows what is saved)
  const ANTEPRIMA = 'ptofAnteprimaScaricata';
  const anteprimaScaricata = () => { try { return !!sessionStorage.getItem(ANTEPRIMA); } catch (e) { return false; } };
  const NON_CONTROLLATO = 'the plan on the portal is not checked in this tab: SIDI.go("home"), the loader, COMPILA.controllaPiano(<the plan\'s ptof>)';

  C.salva = async (opts = {}) => {
    const prova = !!opts.prova;
    if (!prova && !C.pronta) return { salvato: false, errore: 'no applica ended ok on this page load: nothing to save' };
    if (C.pubblicabile) return { salvato: false, errore: 'the Pubblica panel has no Salva: COMPILA.pubblica, after their «sì» in the chat' };
    if (!prova && !pianoControllato()) return (C.ultimo = { salvato: false, errore: NON_CONTROLLATO });
    const bs = bottoniSalva();
    if (bs.length !== 1) return { salvato: false, errore: bs.length + ' Salva buttons on the page' };
    const b = bs[0];
    if (b.disabled) return { salvato: false, errore: 'Salva is disabled on this page' };
    const prima = S.blocked.length;
    const messaggiPrima = messaggi();
    if (prova) S.allowed.salvaProva = true; else { S.allow('salva'); S.inCompilazione = C.pronta; }
    let erroreJs = null;
    try { if (window.jQuery) window.jQuery(b).trigger('click'); else b.click(); } catch (err) { erroreJs = String(err).slice(0, 200); }
    await pausa(200);
    // a page that sends after its own background saves (curricolo/03's quadri orario): wait for the
    // submit (the guard spends the allow on it), a message, or 15 s
    for (let i = 0; i < 75 && (prova ? !S.blocked.slice(prima).some((x) => /a save|submit/.test(x.why + ' ' + x.what)) : S.allowed.salva)
      && !messaggi().some((m) => !messaggiPrima.includes(m)); i++) await pausa(200);
    S.allowed.salvaProva = false;
    const bloccati = S.blocked.slice(prima);
    const errori = messaggi().filter((m) => !messaggiPrima.includes(m));
    const out = { bottone: b.id || t(b.textContent || b.value), errori };
    if (erroreJs) out.erroreJs = erroreJs;
    if (prova) {
      out.salverebbe = bloccati.some((x) => /a save|submit/.test(x.why + ' ' + x.what));
      out.bloccati = bloccati.map((x) => x.why + ' ' + x.what.slice(0, 100));
    } else {
      out.salvato = !S.allowed.salva && !erroreJs;   // the guard spent the allow on the one submit
      if (S.allowed.salva) { S.allowed.salva = false; out.errore = 'the page did not send: ' + (errori.join(' | ') || 'no message'); }
      if (bloccati.length) out.bloccati = bloccati.map((x) => x.why + ' ' + x.what.slice(0, 100));
      C.pronta = null;
    }
    return (C.ultimo = out);
  };

  // ---- the Chiusura: the preview, then Pubblica, only after their «sì» in the chat at that moment ------
  // «Scarica Anteprima» (Gestisci piano, under GENERA PTOF): its handler sets #frm's path to
  // home/storico-piano/download/anteprima and submits; the response is a download, the page stays.
  C.anteprima = async (opts = {}) => {
    const prova = !!opts.prova, b = document.querySelector('.btn-scarica-anteprima'), prima = S.blocked.length;
    const visto = () => S.blocked.slice(prima).some((x) => /Anteprima/.test(x.why));
    if (!prova && !pianoControllato()) return (C.ultimo = { scaricata: false, errore: NON_CONTROLLATO });
    if (!b || b.disabled) return (C.ultimo = { scaricata: false, errore: 'no Scarica Anteprima: SIDI.go("home/gestione")' });
    const out = {};
    S.allowed.anteprima = !prova;
    try {
      if (window.jQuery) window.jQuery(b).trigger('click'); else b.click();
      for (let i = 0; i < 25 && (prova ? !visto() : S.allowed.anteprima); i++) await pausa(200);
      if (prova) out.scaricherebbe = visto();
      else if ((out.scaricata = !S.allowed.anteprima)) sessionStorage.setItem(ANTEPRIMA, (out.at = new Date().toISOString()));
      else out.errore = 'the page did not send';
    } finally {
      S.allowed.anteprima = false;
    }
    const altri = S.blocked.slice(prima).filter((x) => !/Anteprima/.test(x.why));
    if (altri.length) out.bloccati = altri.map((x) => x.why);
    return (C.ultimo = out);
  };

  // On this portal «pubblica» approves and publishes at once (Guida Operativa p. 12: «lo stato del
  // PTOF diviene PUBBLICATO ed il piano risulta contestualmente approvato»): no Approva button.
  const DELIBERE = { dataSedutaCollegio: 'seduta del collegio dei docenti', numeroProtocolloDirigente: "prot. dell'Atto di Indirizzo",
    dataProtocolloDirigente: "data dell'Atto di Indirizzo", dataApprovazioneConsiglioIstituto: 'seduta del Consiglio di Istituto',
    numeroDeliberaConsiglio: 'numero della delibera' };
  const visibile = (sel) => { const m = document.querySelector(sel); return !!(m && m.getClientRects().length); };
  // The plan's state as the page says it: IN LAVORAZIONE, PUBBLICATO, …
  C.statoPiano = () => {
    const g = [...document.querySelectorAll('#frm-approva .form-group')].find((x) => /^Stato:/.test(t(x.textContent)));
    return g ? t(g.textContent).replace(/^Stato:\s*/, '') : null;
  };
  //   COMPILA.pubblica(lesueParole)   after the Pubblica entry's applica ended ok on this page load,
  //                                   and only with their words in the chat at that moment, which must
  //                                   begin with «sì»: «pubblica», then its confirmation's
  //                                   «pubblica»; the guard lets exactly one #frm-approva submit
  //                                   (dispatch pubblica) through. Returns {inviato} or {errore}.
  //   COMPILA.pubblica(null, {prova: true})  the rehearsal: the page's own check runs and its
  //                                   confirmation opens (client-side), then is closed; nothing sent
  C.pubblica = async (parola, opts = {}) => {
    const prova = !!opts.prova;
    if (!prova && !(typeof parola === 'string' && /^\s*s[iì](?![a-zà-ù])/i.test(parola)))
      return (C.ultimo = { inviato: false, errore: 'only after their «sì» in the chat: pass their words' });
    if (!prova && !C.pubblicabile) return (C.ultimo = { inviato: false, errore: 'no applica of the Pubblica entry ended ok on this page load' });
    if (!prova && !pianoControllato()) return (C.ultimo = { inviato: false, errore: NON_CONTROLLATO });
    const form = document.querySelector('#frm-approva');
    const b = document.querySelector('#btn-pubblica');
    if (!form || !b) return (C.ultimo = { inviato: false, errore: 'no Pubblica here: SIDI.go("home/gestione"), SIDI.pannello("approva")' });
    // an Approva button was never seen (the Guida: Pubblica approves too): if the page shows one, stop
    if (document.querySelector('#btn-approva')) return (C.ultimo = { inviato: false, errore: 'an Approva button is on this page, never seen before: stop, tell the maintainer' });
    if (b.disabled) return (C.ultimo = { inviato: false, errore: 'Pubblica is disabled (stato: ' + C.statoPiano() + ')' });
    const stato = C.statoPiano();
    if (stato && !/IN LAVORAZIONE/i.test(stato)) return (C.ultimo = { inviato: false, errore: 'the plan is ' + stato + ', not IN LAVORAZIONE' });
    const mancano = Object.entries(DELIBERE).filter(([n]) => !t((form.querySelector('[name=' + n + ']') || {}).value)).map(([, l]) => l);
    if (mancano.length && !prova) return (C.ultimo = { inviato: false, errore: 'missing: ' + mancano.join(', '), mancano });
    if (!prova && !anteprimaScaricata()) return (C.ultimo = { inviato: false, errore: 'no preview since the last Salva: COMPILA.anteprima()' });
    const prima = S.blocked.length;
    const messaggiPrima = messaggi();
    S.allowed[prova ? 'pubblicaProva' : 'pubblica'] = true;
    const out = { mancano };
    try {
      if (window.jQuery) window.jQuery(b).trigger('click'); else b.click();
      for (let i = 0; i < 25 && !visibile('#pubblicazioneModal') && !visibile('#alertValidazionePubblicazione'); i++) await pausa(200);
      out.conferma = visibile('#pubblicazioneModal');
      out.errori = messaggi().filter((m) => !messaggiPrima.includes(m) && !/Conferma pubblicazione/.test(m));
      if (prova) {
        out.pubblicherebbe = out.conferma;
        if (window.jQuery) window.jQuery('#pubblicazioneModal, #alertValidazionePubblicazione').modal('hide');
      } else if (out.conferma) {
        const p = document.querySelector('#btnProseguiPubblicazione');
        p.click();   // a submit button of #frm-approva: the guard checks its dispatch
        for (let i = 0; i < 25 && S.allowed.pubblica; i++) await pausa(200);
        out.inviato = !S.allowed.pubblica;
        if (!out.inviato) out.errore = 'the page did not send';
      } else {
        out.inviato = false;
        out.errore = 'the page refused: ' + (out.errori.join(' | ') || 'no confirmation');
      }
    } finally {
      S.allowed.pubblica = false;
      S.allowed.pubblicaProva = false;
      C.pubblicabile = false;
    }
    out.bloccati = S.blocked.slice(prima).map((x) => x.why + ' ' + x.what.slice(0, 100));
    return (C.ultimo = out);
  };
})();
