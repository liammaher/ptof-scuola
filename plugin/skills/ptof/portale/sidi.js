// sidi.js: read-only helpers for SIDI's PTOF app (https://miurjb18.pubblica.istruzione.it/PTOF/)
// in the Claude browser pane. Everything here was learnt mapping the portal on 5 December 2026;
// the reasons are in ../mappa-sidi.md.
//
// Install: run this whole file once in the pane (javascript_tool); `python3 portale/sidi_paste.py`
// prints it without comments, ready to paste (about a third shorter). It keeps a copy of itself in
// sessionStorage, because every navigation is a full page load that drops window.SIDI and the
// guard. So begin every later call with  eval(sessionStorage.sidiJs);  then use SIDI.
//
// A pane session, step by step (what worked on 5 December 2026):
//   1. preview_start {url: S.URL}: the pane opens on tab "seed", hidden; show_pane "preview" if
//      the maintainer has to see it. Pass tabId "seed" to every Browser call: editing an .html file in this
//      repo opened it in a new pane tab and made that the active tab (tabs_close it, tabs_select seed).
//   2. Run dove.js (sidi_paste.py --dove): it says where the pane is and what to do. At the IAM
//      login, leave the pane there for the maintainer; when they say "signed in", run dove.js again (the
//      first time it was "Username e/o Password errati"). Never paste this file on the IAM page.
//   3. Paste sidi.js (sidi_paste.py; --crawl-session, about 12,000 characters, for a crawl), then
//      SIDI.scegli(), wait 2 s, SIDI.home(). For a crawl, also sidi_paste.py --crawl (it begins
//      with eval(sessionStorage.sidiJs), which crawl.js needs). The pane cannot read local files:
//      the printed text goes whole into one javascript_tool call.
//   4. Work in browser_batch: [SIDI.go/open, computer wait 2, eval(sessionStorage.sidiJs);
//      eval(sessionStorage.sidiCrawlJs); <read>; SIDI.go(next)], chained, up to about 16 actions.
//   5. Pages reached through the menus are POSTed and all show /PTOF/index: never tell a page by
//      location.pathname (crawl.js keeps the active menu links). Area links carry ?token=: never
//      copy those URLs.
//   6. Clicking: prefer find + ref to screenshot coordinates (a 0.5 screenshot reported an 800x1098
//      frame for a 587 px wide page at dpr 2).
//   7. javascript_tool returns a 20,000-character string whole, takes top-level await, and several
//      read-only calls can go in one message.
//   8. The catalogue in localStorage outlives the session (53 records from an earlier one were
//      still there): SIDI.catalogo() to see it, SIDI.catalogoSvuota() before a fresh full crawl.
//   9. Downloads can be dropped silently by the pane (the catalogue export was): check
//      ~/Downloads; for the catalogue, crawl.js has the text fallback (catalogoTesto).
//
//   SIDI.go('curricolo/06')        open a page from the menus (never the Pulisci link, which
//                                  carries the same data-path)
//   SIDI.open('attivita', 30)      open a detail through its link (data-attivita="30"); one per
//                                  page load, from a fresh load of the list page
//   SIDI.home()                    triennio, anno, stato, versione
//   SIDI.page({from, max})         the page as text: headings, fields, ticks, editor lengths,
//                                  checklist voci, tables, detail links
//   SIDI.voci()                    the new-style checklists (Innovazione, Benessere, Territorio…)
//   SIDI.ampliamento()             one ampliamento initiative, field by field
//   SIDI.links()                   every detail link on the page, and whether the guard blocks it
//   SIDI.storico()                 the published versions (Storico piano page)
//   SIDI.allow('pdf' | 'zip')      let the next Genera PDF / zip download through, only with
//                                  the maintainer's OK (it lands in ~/Downloads; see pdf_check.py)
//                                  (Scarica Anteprima is not zip's: COMPILA.anteprima only)
//   SIDI.blocked                   what the guard stopped on this page load
//
//   SIDI.scegli()                  on Scelta contesto, pick the school set and press Seleziona
//   SIDI.open('.btn-dettaglio-pfpd', 3)   rows without data attributes (Piano di formazione):
//                                  a class, and the value of the row's hidden <input name=item>
//   SIDI.pdf('scelte-strategiche') Genera PDF for an area, after SIDI.allow('pdf')
//   SIDI.PAGINE                    every page in portal order, with the reader that suits it
//   SIDI.SCRIVONO                  every call known to change data (all blocked)
//   SIDI.COLLEGAMENTI_RAV          which forms can link to a RAV pair
//   SIDI.testi() SIDI.allegati() SIDI.righe()           editors, attached files, tables
//   SIDI.funzionigramma() SIDI.organico()               Organizzazione > Modello organizzativo
//   SIDI.rete() SIDI.formazione()                       reti and training detail pages
//   SIDI.contesto() SIDI.attrezzature()                 Scuola e contesto pages
//
// Added in the late pass (5 December 2026, night):
//   SIDI.voci({testi: true})       also the Approfondimento text of each ticked voce
//   SIDI.attivita()                the "Lista attività" voci of a checklist page: saved or not,
//                                  rows, repeatable, the scheda URL Aggiungi would open (not opened)
//   SIDI.confronta(stato)          a checklist page against a snapshot (catalogo/stato-5dic.json): ticks added / removed,
//                                  activities added, ticked voci still without text or stato
//                                  (for the final check after the head teacher fills it)
//   SIDI.monteOre()                Curricolo > Ed. civica "Monte ore annuale", class by class
//   SIDI.caselle('rapportoScuolaFamiglia')   checkboxes whose name starts so, with labels
//   SIDI.risorse()                 Inclusione > risorseInterne / risorseEsterne detail, by group
//   SIDI.obiettiviPdm()            PdM percorso detail: the linked obiettivi di processo
//   SIDI.SCHEDA_ATTIVITA SIDI.NOTA_188974 SIDI.DOCUMENTI SIDI.COPPIE SIDI.AREE_PROCESSO
//   SIDI.STATO_5DIC
//
// Added with the Guida Operativa (5 December 2026, afternoon):
//   SIDI.GUIDA                     which pages of the Guida Operativa v2.0 cover each portal page
//   SIDI.documenti()               on Documenti, manuali, FAQ: the manuals listed
//   SIDI.allow('documento')        let one manual open / be saved, only with the maintainer's OK
//   SIDI.salvaPdf()                on the manual's inline tab: save it to ~/Downloads, then
//                                  python3 portale/pdf_check.py save --as <name>
// The catalogue (December 2026): crawl.js, pasted after this file, reads a whole page into data
// (every field, voce, action, list and note, with a fingerprint): SIDI.crawl(key). See crawl.js
// and catalogo.py. Its export is the one <a download> of a blob, after SIDI.allow('catalogo'); if
// the pane drops that download, crawl.js gives the same export as tagged text (catalogoTesto).
// Offline copies for banco.py (5 December 2026, night): SIDI.allow('istantanea') (the maintainer's OK; it
// lasts one page load) lets SIDI.istantanea(key) save the open page as a scrubbed copy (a data:
// link) and SIDI.salvaAsset(path) save one /PTOF/assets/ file. Nothing is sent: both are downloads.
// Short paste: python3 portale/sidi_paste.py --lite leaves out the single-page readers (ampliamento,
// testi … obiettiviPdm), about a quarter shorter; the guard, navigation, home/page/voci/attivita/confronta
// and all the data stay.
//
// Every helper was run live on 5 December 2026, and every reader's output matched what the map
// had recorded by hand (contesto 1,004/1,117 characters; testi 972; funzionigramma 31 rows;
// organico 6 rows; rete 1; formazione docenti 10 and ATA 1, both with no RAV field). The late-pass
// readers were run live the same night against the values in the map (results at the end of the file).
//
// "Sessione scaduta" (the PTOF app times out when idle; the next navigation answers 403 with
// "Sessione scaduta. Effettuare nuovamente l'accesso."): Claude takes the pane back itself.
// Never just tell the maintainer the session expired:
//   1. navigate the pane to S.LOGIN (https://sidi.pubblica.istruzione.it/sidi-web/);
//   2. if SIDI is still signed in (page "Applicazioni SIDI"; on 5 Dec 2026 it was, only PTOF had
//      timed out), navigate to S.URL: it lands on Scelta contesto. Then SIDI.scegli(): no login;
//   3. if it redirects to the ministry login (iam.pubblica.istruzione.it/iam-ssum/sso/login?goto=…),
//      leave the pane on that page and ask the maintainer to sign in there; then step 2.
// sessionStorage survives all this in the same tab, so eval(sessionStorage.sidiJs) still works.
//
// The maintainer signs in (never write the credentials anywhere). Picking the school in Scelta contesto is
// Claude's job, with SIDI.scegli(): never ask the maintainer to do it. An area link (SIDI.go('curricolo'))
// lands on the area's first page with ?token=… in the URL: never copy those URLs anywhere.
//
// After go() or open(), wait 2 s before the next call: the pane refuses calls while the tab
// loads ("tab is loading"). In a browser_batch: call, wait 2, eval + read.
//
// The guard (armed on every eval) stops, whatever the click or script:
//   - any fetch or XHR. On 5 December a GET to /PTOF/ajax/rav/priorita-traguardi/<area> replaced
//     RAV pairs: on this portal a GET can write, so no call is ever made from here;
//   - form submits other than the menu forms #frm and #frmDettaglio, which covers Salva
//     (#but-salva submits #form-sezione) and every detail page's own save. Two exceptions:
//     Scelta contesto (#sceltaContestoMA) for the school set only, and the anonymous form the
//     Piano di formazione builds to open a row (POST to /PTOF/<area>/dettaglio/…, hidden inputs only);
//   - delete links that carry no data attribute: any class with btn-del, elimina or cancella,
//     or a trash icon inside;
//   - paths that delete or import: home/eliminaSezione, home/importaBat, <area>/eliminaSottosezione,
//     anything with "elimina";
//   - buttons and links whose text or attributes say Pulisci, Salva, Importa, Elimina, Cancella,
//     Conferma, Prosegui (the confirm in the Pulisci dialogs), Procedi (deletes a funzionigramma
//     group at once, after its box is unticked), Azzera, Aggiungi (opens an empty new
//     item: data-attivita="0" etc.), Esci or Cambia profilo, and the Gestisci piano menu: Nuovo,
//     Copia, Aggiorna, Genera PTOF, Approva e pubblica, Annulla pubblicazione;
//   - Genera PDF, the Storico piano downloads and attachment downloads (.btn-download), and the
//     manuals on Documenti, manuali, FAQ (opening or saving one), unless SIDI.allow() was called for it;
//   - Scarica Anteprima, but through COMPILA.anteprima (one download, before their «sì» to Pubblica).
// If the guard is changed mid-session, reload the page (SIDI.go) before relying on it: the click
// listener of the old copy stays armed until the next page load.
// Nothing here saves by itself. The filler is compila.js: it arms SIDI.allow('salva') for exactly
// one Salva of the page it has just filled and read back (the button, then one save form that
// neither deletes nor imports); everything else above stays blocked.

(function install() {
  try { sessionStorage.setItem('sidiJs', '(' + install.toString() + ')()'); } catch (e) {}

  const t = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const main = () => document.querySelector('#main-container') || document.body;
  const S = (window.SIDI = window.SIDI || {});
  S.blocked = S.blocked || [];
  S.allowed = S.allowed || {};

  // ---- What we know about the app --------------------------------------------------------

  S.URL = 'https://miurjb18.pubblica.istruzione.it/PTOF/';
  S.LOGIN = 'https://sidi.pubblica.istruzione.it/sidi-web/';   // after Sessione scaduta (see top)
  // The school to pick in Scelta contesto: its codice meccanografico (scuola.json), which the loader
  // (sidi_paste.py --carica, or the hand paste) writes to localStorage before this runs.
  S.SCUOLA = (() => { try { return localStorage.getItem('ptof:scuola') || ''; } catch (e) { return ''; } })();
  S.scuola = (c) => {   // set it by hand (a session with no loader)
    if (!/^[A-Z]{4}\d[A-Z0-9]{5}$/.test(c || '')) return 'not a codice meccanografico: ' + c;
    localStorage.setItem('ptof:scuola', c);
    S.SCUOLA = c;
    return 'school set: ' + c;
  };
  S.AREE = {                 // home rows: Genera PDF button, its path, the file it downloads
    'scuola-contesto': { pdf: 'btnGeneraPdf01', path: 'home/generaPdf/01', file: 'LA SCUOLA E IL SUO CONTESTO.pdf' },
    'scelte-strategiche': { pdf: 'btnGeneraPdf02', path: 'home/generaPdf/02', file: 'LE SCELTE STRATEGICHE.pdf' },
    'curricolo': { pdf: 'btnGeneraPdf03', path: 'home/generaPdf/03', file: "L'OFFERTA FORMATIVA.pdf" },
    'modello-organizzativo': { pdf: 'btnGeneraPdf04', path: 'home/generaPdf/04', file: 'Organizzazione.pdf' },
    'monitoraggio': { pdf: null, path: 'home/generaPdf/05' },  // handler exists, no button
  };
  // <solo-mappa> sidi_paste.py --crawl-session drops this block: not needed to crawl.
  // Every page, in portal order (top menu, then side menu). The first page of each area is where
  // its area link lands. The reader is the SIDI helper that reads the page best (page() always works).
  S.PAGINE = [
    ['scuola-contesto/03', 'Anagrafica scuola', 'page, allegati (funzionigramma PDF)'],
    ['scuola-contesto/02', 'Analisi del contesto e dei bisogni del territorio', 'contesto'],
    ['scuola-contesto/04', 'Ricognizione attrezzature e infrastrutture materiali', 'attrezzature'],
    ['scuola-contesto/05', 'Risorse professionali', 'page, righe'],
    ['scelte-strategiche/02', 'Priorità desunte dal RAV', 'page'],
    ['scelte-strategiche/03', 'Obiettivi formativi prioritari', 'page'],
    ['scelte-strategiche/04', 'Piano di miglioramento', "page; open('prgpercorso', n) + obiettiviPdm"],
    ['scelte-strategiche/05', 'Principali elementi di innovazione', "page, voci; open('codarea', nn); in area 05 open('codpercorso', n) (Percorsi curricolari)"],
    ['scelte-strategiche/07', 'Iniziative PNRR Missione 1.4', 'page'],
    ['scelte-strategiche/08', 'Mission e Vision', 'testi'],
    ['curricolo/02', 'Traguardi attesi in uscita', 'page'],
    ['curricolo/04', 'Curricolo di Istituto', "page, monteOre; open('obiettivo', nn), open('prginiziativa', n) (Iniziative di sensibilizzazione)"],
    ['curricolo/03', 'Insegnamenti e quadri orario', 'page'],
    ['curricolo/08', 'Valutazione degli apprendimenti', 'page'],
    ['curricolo/06', "Ampliamento dell'offerta formativa", "open('attivita', n) + ampliamento"],
    ['curricolo/07', 'Attività previste in relazione al PNSD', 'page'],
    ['curricolo/09', 'Inclusione', "page, voci, attivita, caselle('rapportoScuolaFamiglia'); open('action', '/PTOF/curricolo/dettaglio/09/risorseInterne') + risorse"],
    ['curricolo/17', 'Internazionalizzazione', 'voci, attivita (ITZ, 7 ambiti)'],
    ['curricolo/15', 'STEM/STEAM', 'page'],
    ['curricolo/16', 'Continuità/Orientamento', 'voci, attivita (CON, 63); page for the moduli'],
    ['curricolo/18', 'Percorsi connessi con la filiera formativa tecnologico-professionale', 'page'],
    ['curricolo/19', 'Benessere a scuola e prevenzione disagio e fragilità', 'voci, attivita'],
    ['curricolo/20', 'Progetti in raccordo con il territorio', 'voci, attivita'],
    ['modello-organizzativo/07', 'Aspetti generali', 'testi'],
    ['modello-organizzativo/02', 'Modello organizzativo', 'funzionigramma, organico'],
    ['modello-organizzativo/03', "Organizzazione Uffici e modalità di rapporto con l'utenza", 'page'],
    ['modello-organizzativo/04', 'Reti e Convenzioni attivate', "righe; open('progrete', n) + rete"],
    ['modello-organizzativo/05', 'Piano di formazione del personale docente', "righe; open('.btn-dettaglio-pfpd', n) + formazione"],
    ['modello-organizzativo/06', 'Piano di formazione del personale ATA', "righe; open('.btn-dettaglio-pfata', n) + formazione"],
    ['monitoraggio/01', 'Introduzione', 'page (placeholder: "in fase di analisi e implementazione")'],
  ];
  // Calls that change data, seen in the app's scripts (5 December 2026). The guard blocks each.
  S.SCRIVONO = [
    'home/eliminaSezione/0N (Pulisci sezione: deletes the whole area)',
    'home/importaBat (Importa da PTOF precedente: wipes the PTOF in lavorazione, once only)',
    '<area>/eliminaSottosezione/<nn> (Pulisci in a page, then Prosegui)',
    '#but-salva -> #form-sezione (Salva); every detail page has its own save form',
    'POST /PTOF/ajax/deleteSingleAreaRav (deletes a priorità-traguardo pair)',
    'GET /PTOF/ajax/rav/priorita-traguardi/<area> (Importa priorità e traguardi: WRITES, new pair IDs)',
    '/PTOF/ajax/rav/opportunita-vincoli (Importa opportunità e vincoli: assume it overwrites Analisi del contesto)',
    'IMPORTA PUNTI DI FORZA E DEBOLEZZA (Inclusione: assume it overwrites Analisi del contesto)',
    '#hrefCancella (deletes a PdM percorso)',
    'data-progrete-elimina (deletes a rete); data-idazn-elimina, data-idmod-elimina (STEM azione, modulo)',
    'a.btn-del-pfpd / a.btn-del-pfata -> /PTOF/modello-organizzativo/cancella/… (deletes a training activity)',
    'a.eliminaRiga (removes an Altro row in Ricognizione attrezzature, until Salva)',
    'GET /PTOF/ajax/rav/obiettiviProcesso/<percorso> (Importa obiettivi dal RAV on a PdM percorso: rebuilds the list; assume it writes)',
    'a.eliminaObiettivo (removes an obiettivo from a PdM percorso, until Salva: school-written -> flagIsEliminato, RAV -> unticked box)',
    'button.btn-modifica-obiettivo data-obiettiviravindex=-1 ("Aggiungi nuovo obiettivo di processo": a pop-up, then a linked school-written row, until Salva)',
    '.apri-attivita data-attivita=0 -> #frmAttivitaVoce /PTOF/curricolo/dettaglio/attivita-voce/<nn>/<GRP>/<g>/<n>/<occ>/0 (new activity scheda: may create a record)',
    '.elimina-attivita -> …/attivita-voce/…/<id>/elimina (deletes an activity at once)',
    '.elimina-occorrenza (removes a repeatable voce and its activities at the next Salva)',
    '.aggiungi-occorrenza ("Aggiungi un\'altra voce": clones a repeatable voce; written at the next Salva)',
  ];
  // Where a priorità-traguardo pair can be linked (what makes it impossible to delete). Checked on
  // every form on 5 December 2026: the training plans have no such field.
  S.COLLEGAMENTI_RAV = {
    'PdM percorso': 'listaAreePriorita[i].prioritaRows[j].flagHasPercorso',
    'Ampliamento': 'prioritaStrategiche.aree[i]…checked + .numPrtTrg',
    'Piano di formazione docenti / ATA': null,
  };
  S.AREE_RAV = { 20: 'Risultati infanzia', 21: 'Risultati scolastici', 22: 'Prove standardizzate',
    23: 'Competenze chiave europee', 24: 'Risultati a distanza', 25: 'Benessere a scuola' };
  // Pair id (numPrtTrg, as on the portal since the incident) -> RAV area. 23 has none.
  S.COPPIE = {};   // a school's own pairs: read live (numPrtTrg), never kept here
  // Aree di processo of the PdM obiettivi (data-codarearav on a percorso detail, read live).
  S.AREE_PROCESSO = { 31: 'Curricolo, progettazione e valutazione', 32: 'Ambiente di apprendimento',
    33: 'Inclusione e differenziazione', 34: "Continuita' e orientamento",
    35: 'Orientamento strategico e organizzazione della scuola', 36: 'Sviluppo e valorizzazione delle risorse umane',
    37: 'Integrazione con il territorio e rapporti con le famiglie' };

  // Documenti, manuali, FAQ (top menu) = sidi-web/dettaglio-documento/piattaforma-ptof, page dated
  // 26 October 2026. Reading the page is fine (SIDI.documenti()); each PDF is a download: only with
  // the maintainer's OK. It is another origin (sidi.pubblica.istruzione.it), so paste sidi.js there too: the
  // sessionStorage copy of the PTOF origin is not visible there. What happened on 5 December 2026:
  //   - the page shows no sizes, and the links (/sidi-web/documents/20182/<folder>/<file>.pdf/<uuid>?t=…)
  //     need the SIDI login: a HEAD from the shell gets a 302 to the IAM login. Size only after;
  //   - a click opens the PDF inline (contentType application/pdf, Chrome's viewer in a closed
  //     shadow root): get_page_text and the network body are empty, nothing reaches ~/Downloads;
  //   - SIDI.allow('documento') then SIDI.salvaPdf() on that tab saves it through a same-origin
  //     <a download> (a plain navigation, no fetch). Chrome keeps the URL's name, "(1)" included.
  //     Then  python3 portale/pdf_check.py save --as <name>.
  S.DOCUMENTI = {
    pagina: 'https://sidi.pubblica.istruzione.it/sidi-web/dettaglio-documento/piattaforma-ptof',
    pdf: ['Guida Operativa PTOF 2025-2028 (Versione 2.0)', 'Guida operativa PTOF CPIA 2025-2028 (Versione 1.8)',
      'Guida_RAV_PTOF_Infanzia_2026-27'],
    scaricati: { 'Guida Operativa PTOF 2025-2028 (Versione 2.0)': 'materiale/pdf-portale/guida-operativa-ptof-2025-2028-v2.0.pdf' },
    faq: 'https://snv.pubblica.istruzione.it/snv-portale-web/public/ptof/ptofFaq',  // the Guida's last page
  };

  // The Guida Operativa v2.0 (November 2026, 116 pages; printed "Pag. n" = PDF page n), page by
  // page. Read it before opening a form on the portal to learn its fields: it has a screenshot of
  // almost every page and detail scheda, and says which fields are required.
  //   pdftotext -f 95 -l 99 -layout materiale/pdf-portale/guida-operativa-ptof-2025-2028-v2.0.pdf -
  S.GUIDA = {
    file: 'materiale/pdf-portale/guida-operativa-ptof-2025-2028-v2.0.pdf',
    pagine: {
      'accesso, Scelta della triennalità, Menù di gestione del piano': '4-12',
      'scuola-contesto/03': '14-15', 'scuola-contesto/02': '16', 'scuola-contesto/04': '16-17', 'scuola-contesto/05': '17-19',
      'scelte-strategiche/02': '20', 'scelte-strategiche/03': '21', 'scelte-strategiche/04': '22-27',
      'scelte-strategiche/05': '28-42 (area 05 Contenuti e curricoli, its percorsi and sperimentazioni: 32-35)', 'scelte-strategiche/07': '43-45', 'scelte-strategiche/08': '46-47',
      'curricolo/02 + curricolo/04': '48-58', 'curricolo/03': '59-61', 'curricolo/08': '62-63', 'curricolo/06': '64-66',
      'curricolo/07': '67-68', 'curricolo/09': '69-75', 'curricolo/17': '76-78', 'curricolo/15': '79-82',
      'curricolo/16': '83-86', 'scuola-lavoro (secondo ciclo only, not on this portal)': '87-89', 'curricolo/18': '90-94',
      'curricolo/19': '95-99', 'curricolo/20': '100-101',
      'modello-organizzativo/07': '102', 'modello-organizzativo/02': '103-105', 'modello-organizzativo/03': '106-108',
      'modello-organizzativo/04': '109-110', 'modello-organizzativo/05': '111-112', 'modello-organizzativo/06': '113-114',
      'monitoraggio/01': '115', 'FAQ (link only)': '116',
      'scheda Aggiungi attività': '78-79 (ITZ, screenshot 78), 84 (CON), 98-99 (BEN, screenshot 99), 100-101 (PRT)',
    },
  };

  // The MIM note that opened the 2026/27 update (m_pi.AOODGOSV prot. 188974, 22 October 2026; a
  // public copy was read, not the portal). What it says about the platform, in short.
  S.NOTA_188974 = {
    rav: 'RAV changes reach the PTOF only by a new import, after the RAV is republished; then check the PdM percorsi are still linked',
    pdm: ['"Aggiornamento dei percorsi": Modalità di monitoraggio, Esiti, Riprogettazione, only where there are scostamenti',
      '"Motivazione percorsi scelti" is now required',
      'Ampliamento activities linked to a percorso flow into it automatically',
      'no more limit of three activities per percorso'],
    ampliamento: 'new fields: metodologie, raccordo con il territorio (at least one rete), PdM (at least one percorso), fondi (FIS, PON, PNRR, altro)',
    nuoveSottosezioni: ['Inclusione: PAI voce; Criteri di valutazione and Continuità e orientamento required; checklist in 4 macroaree',
      'Internazionalizzazione: description + Ambiti di intervento (with CertiLingua) and their schede',
      'Benessere a scuola: 4 macroaree', 'Continuità/orientamento: short description + 6 macroaree',
      'Progetti in raccordo con il territorio: Agenda Sud/Nord, Piano Estate, regionali, altro',
      'Modello organizzativo: Pentamestre and Periodo unico; Figure e funzioni -> Funzionigramma'],
    ordine: 'Organizzazione (reti, funzionigramma) -> Scelte strategiche (obiettivi, import, PdM) -> Offerta formativa (schede) -> final check',
  };

  // The activity scheda behind "Lista attività" (Benessere 19, Territorio 20, Inclusione 09,
  // Continuità 16, Internazionalizzazione 17). Learnt from the pages' shared inline script; the
  // scheda itself was never opened: no activity exists anywhere, and opening id 0 creates one.
  S.SCHEDA_ATTIVITA = {
    url: '/PTOF/curricolo/dettaglio/attivita-voce/<nn>/<GRP>/<g>/<n>/<occorrenza>/<id>',  // id 0 = new
    form: '#frmAttivitaVoce',          // only the token; the guard blocks it (a save form, not #frm)
    elimina: '<url>/elimina',          // .elimina-attivita after "Confermare l'eliminazione dell'attivita'?": immediate
    spunta: 'the tick of the voce is written by saving the scheda, not by the page Salva',
    avvisoPagina: "Le altre modifiche non salvate di questa pagina andranno perse. Continuare?",  // on a voce not yet saved
    avvisoMonitoraggio: 'Sarà possibile aggiungere attività una volta compilati e salvati i campi del monitoraggio attuativo',  // ITZ voci
    // Confirmed from the portal's Guida Operativa v2.0 (pp. 78-79, 84, 98-101; screenshots pp. 78, 99),
    // saved as materiale/pdf-portale/guida-operativa-ptof-2025-2028-v2.0.pdf. Portal order; * = required.
    campi: ['* Titolo attività', '* Classe (free text)', 'Destinatari',
      "* Descrizione sintetica dell'attività, con eventuale indicazione dell'area tematica di riferimento",
      'Obiettivi formativi prioritari del PTOF (checkboxes: only those ticked in Scelte strategiche)',
      'Priorità desunte dal RAV (accordion per RAV area, a checkbox per pair)', '* Risultati attesi',
      'Risorse materiali necessarie (textarea)', 'Risorse professionali (textarea)',
      "Collegamento con i progetti PNRR dell'istituzione scolastica (Sì/No, default No)",
      'Metodologie (checkbox groups A-E)', 'Attività svolta in rete (Sì/No; Sì lists the reti)',
      'Attività collegata al piano di miglioramento (Sì/No; Sì lists the percorsi)',
      'Attività realizzata con i seguenti fondi (Fondo FIS, PON, PNRR, Agenda SUD, Agenda Nord, Piano estate, Altro)'],
    nonCi: 'no scuola-lavoro, no Periodo, no "riprendi" picker, no Eventuale approfondimento (the MIM note had suggested otherwise)',
    comandi: 'Salva and Indietro in the left column, under the menu; the voce name in a yellow band on top',
  };
  // </solo-mappa>
  S.PAGINE_VOCI = { BEN: 'curricolo/19', PRT: 'curricolo/20', INC: 'curricolo/09', CON: 'curricolo/16', ITZ: 'curricolo/17' };

  // <solo-mappa> sidi_paste.py --crawl-session drops this block: not needed to crawl.
  // What the checklist pages held on 5 December 2026 (ticked keys without the trailing |1; no
  // activity anywhere). SIDI.confronta(stato) compares the open page with a school's snapshot.
  S.STATO_5DIC = {};   // a snapshot is the school's: SIDI.confronta(<its JSON>), e.g. portale/catalogo/stato-5dic.json

  // </solo-mappa>
  // ---- The guard ---------------------------------------------------------------------------

  const BAD_PATH = /elimina|importa|pulisci|salva|cancella|upload|deleteFile|\/ajax\//i;
  const ANTEPRIMA = /^home\/storico-piano\/download\/anteprima$/;   // Scarica Anteprima's #frm path
  // The second line: Gestisci piano's menu (Guida Operativa pp. 9-12), never opened: start, copy,
  // delete, generate or publish the plan.
  // «Procedi»: unticking a funzionigramma group (A-E) opens «Conferma cancellazione», and Procedi posts
  // modello-organizzativo/cancella/02/dettaglio/funzionigramma/gruppo at once, deleting the group's
  // rows without Salva (offline bench, 5 December 2026). BAD_PATH stops that form too.
  const BAD_TEXT = new RegExp('\\b(pulisci|salva|importa|elimina|cancella|conferma|azzera|aggiungi|prosegui|procedi|esci|cambia profilo'
    + '|nuovo|copia|aggiorna|genera ptof|approva|pubblica|annulla pubblicazione)\\b', 'i');
  const NEW_ITEM = ['attivita', 'percorso', 'azionePrincipale', 'moduloPrincipale', 'dettaglio'];

  // The scheda attività the aggiungi allow opens: 0 (a new one, SIDI.allow('aggiungi')) or the id of
  // a saved one COMPILA.apriScheda found by its title (digits only; anything else opens nothing)
  const schedaId = () => (S.allowed.aggiungi === true ? '0' : /^[1-9]\d*$/.test(String(S.allowed.aggiungi)) ? String(S.allowed.aggiungi) : 'x');

  // Why the guard would stop a click on el, or '' if it may go.
  function danger(el) {
    if (!el || !el.matches) return '';
    // compila.js's Salva: SIDI.allow('salva') lets the page's own Salva button through, once
    // (salvaProva, the rehearsal: the button's own checks run, the save form stays blocked)
    if ((S.allowed.salva || S.allowed.salvaProva) && isSalva(el)) return '';
    // compila.js's scheda (SIDI.allow('aggiungi')): the voce's own «Aggiungi attività» (data-attivita
    // 0, a new record), or the pencil of the one saved activity COMPILA.apriScheda named (the allow
    // holds its id), once; the page then submits #frmAttivitaVoce to …/attivita-voce/…/<id>
    if (S.allowed.aggiungi && el.matches('.apri-attivita[data-attivita="' + schedaId() + '"]')) return '';
    // compila.js's new record (SIDI.allow('nuovo'), S.nuovo = the plan's attribute, e.g. prgpercorso):
    // the list's one data-<attr>="0" link («Aggiungi …»), once
    if (S.allowed.nuovo && nuovoCombacia(el) && !DELETES.test(el.outerHTML)) return '';
    // compila.js's rimuovi (SIDI.allow('rimuovi')): the one PdM obiettivo the plan names. Its trash
    // link (the row compila marked), then the «Conferma cancellazione» modal's Elimina, once each.
    // Client-side only: the row is marked flagIsEliminato and goes with the page's Salva.
    if (S.allowed.rimuovi && el.matches('a.eliminaObiettivo[data-sidi-rimuovi]')) return '';
    if (S.allowed.rimuoviConferma && el.matches('#modalConfirmRegister .btnConferma')
      && /^Conferma cancellazione$/.test(t((el.closest('.modal').querySelector('.modal-title') || {}).textContent))) return '';
    // compila.js's obiettivo (SIDI.allow('obiettivo')): a new PdM obiettivo di processo the plan names.
    // The area's «Aggiungi nuovo obiettivo di processo» (the button compila marked, obiettiviravindex
    // -1: never a row's pencil), then the pop-up's «Conferma» once the pop-up holds the obiettivo's
    // text box. Client-side only (baseModal, no submit): the new row goes with the page's Salva.
    if (S.allowed.obiettivo && el.matches('button.btn-modifica-obiettivo[data-obiettiviravindex="-1"][data-sidi-obiettivo]')) return '';
    if (S.allowed.obiettivoConferma && el.matches('#modalConfirmRegister .btnConferma')
      && el.closest('.modal').querySelector('.descrizioneObjeUte')
      && /^Piano di miglioramento$/.test(t((el.closest('.modal').querySelector('.modal-title') || {}).textContent))) return '';
    // Gestisci piano's panels (SIDI.pannello): «GENERA PTOF» and «APPROVA E PUBBLICA» only show a
    // panel of the same page (a[data-show], no href; the page's handler toggles display). One click.
    if (S.allowed.pannello && el.matches('a[data-show="' + S.allowed.pannello + '"]:not([disabled])')) return '';
    // compila.js's Chiusura, only after their «sì» in the chat at that moment (COMPILA.pubblica arms
    // it): «pubblica», its confirmation's «pubblica», then one submit of #frm-approva with dispatch
    // pubblica (formDanger). On this portal Pubblica also approves (Guida Operativa p. 12): there is
    // no Approva button. pubblicaProva (the rehearsal): the first button only, which opens the
    // confirmation client-side; its «pubblica» stays blocked.
    if (S.allowed.pubblica && el.matches('#btn-pubblica, #btnProseguiPubblicazione')) return '';
    if (S.allowed.pubblicaProva && el.matches('#btn-pubblica')) return '';
    if (el.matches('[class*=btnGeneraPdf]')) return S.allowed.pdf ? '' : 'Genera PDF needs SIDI.allow("pdf")';
    // .btn-download is both the Storico piano zip and an attachment's download (e.g. the funzionigramma PDF)
    if (el.matches('.btn-scarica-piano, .btn-download')) return S.allowed.zip ? '' : 'download (zip or attachment) needs SIDI.allow("zip")';
    // crawl.js's export: a file built in the page (a blob), no request leaves it
    if (el.matches('a[download][href^="blob:"]')) return S.allowed.catalogo || S.allowed.istantanea ? ''
      : 'the catalogue export or a page copy needs SIDI.allow("catalogo") / SIDI.allow("istantanea")';
    // crawl.js's offline copies for banco.py: the page's own scripts, saved through a same-origin
    // <a download> (a plain navigation of a static file, no fetch). The maintainer's OK, 5 December 2026 night.
    if (el.matches('a[download][href^="/PTOF/assets/"]')) return S.allowed.istantanea ? '' : 'a page script copy needs SIDI.allow("istantanea")';
    // a page copy as a data: URL (the pane drops blob downloads): built in the page, no request
    if (el.matches('a[download][href^="data:text/html"]')) return S.allowed.istantanea ? '' : 'a page copy needs SIDI.allow("istantanea")';
    // Documenti, manuali, FAQ: opening a manual (it shows inline) and saving it (SIDI.salvaPdf)
    if (el.matches('a[download],a[href*="/sidi-web/documents/"]')) return S.allowed.documento ? '' : 'a Documenti PDF needs SIDI.allow("documento")';
    if (el.matches('#but-salva, #hrefCancella')) return 'save or delete button';
    // Piano di formazione rows delete through a.btn-del-pfpd / btn-del-pfpa: no data attribute,
    // only a class and a trash icon.
    if (el.matches('[class*="btn-del"], [class*="elimina"], [class*="cancella"]') || el.querySelector('.fa-trash, .fa-trash-o')) return 'delete button (' + el.className + ')';
    for (const a of el.attributes) {
      if (/elimina|cancella/i.test(a.name)) return 'delete link (' + a.name + ')';
      if (a.name === 'data-path' && BAD_PATH.test(a.value)) return 'path ' + a.value;
      if (a.name === 'data-action' && BAD_PATH.test(a.value)) return 'action ' + a.value;
    }
    // compila.js's new record (SIDI.allow('nuovo') with S.nuovo = the plan's attribute): that one link
    for (const k of NEW_ITEM) if (el.dataset[k] === '0') return 'opens a new empty item';
    const words = t(el.textContent + ' ' + (el.value || '') + ' ' + (el.title || ''));
    if (BAD_TEXT.test(words)) return 'button "' + words.slice(0, 40) + '"';
    return '';
  }
  S.danger = danger;
  // The page's Salva button (not one in a modal): its text is exactly «Salva».
  // S.nuovo: the plan's attribute (data-<attr>="0"), the class of an «Aggiungi …» button ('.x'), or
  // an object of data attributes that must all
  // match ({cod: '005', prg: '0'}: the Aggiungi of one funzionigramma group)
  function nuovoCombacia(el) {
    if (!S.nuovo || !el.dataset) return false;
    if (typeof S.nuovo === 'string' && S.nuovo.startsWith('.')) return el.matches(S.nuovo) && /aggiungi/i.test(el.textContent);
    if (typeof S.nuovo === 'string') return el.dataset[S.nuovo] === '0';
    const kv = Object.entries(S.nuovo);
    return kv.length > 0 && kv.some(([, v]) => String(v) === '0') && kv.every(([k, v]) => el.dataset[k] === String(v));
  }
  function isSalva(el) {
    // the page's Salva, or a row pop-up's own Salva (modello-organizzativo/02: .btnConferma «Salva»;
    // the delete confirmations in the same modal say «Elimina», never «Salva»)
    return (!el.closest('.modal') || el.matches('.modal .btnConferma'))
      && el.matches('#btn-salva, #but-salva, .btn-salva, button, input[type=button], input[type=submit], a.btn')
      && /^salva$/i.test(t(el.textContent || el.value));
  }
  const DELETES = /elimina|importa|pulisci|cancella|deleteFile|\/ajax\//i;

  // A click the guard let through on a one-shot allow spends it (danger() itself stays pure: the
  // crawl calls it to sort a page's actions).
  function spendi(el) {
    if (!el || !el.matches) return;
    if (S.allowed.rimuovi && el.matches('a.eliminaObiettivo[data-sidi-rimuovi]')) { S.allowed.rimuovi = false; S.allowed.rimuoviConferma = true; }
    else if (S.allowed.rimuoviConferma && el.matches('#modalConfirmRegister .btnConferma')) S.allowed.rimuoviConferma = false;
    else if (S.allowed.obiettivo && el.matches('button.btn-modifica-obiettivo[data-sidi-obiettivo]')) { S.allowed.obiettivo = false; S.allowed.obiettivoConferma = true; }
    else if (S.allowed.obiettivoConferma && el.matches('#modalConfirmRegister .btnConferma')) S.allowed.obiettivoConferma = false;
    else if (S.allowed.nuovo && nuovoCombacia(el)) { S.allowed.nuovo = false; S.nuovo = null; }
    else if (S.allowed.pannello && el.matches('a[data-show]')) S.allowed.pannello = false;
  }

  function stop(why, what) {
    S.blocked.push({ why, what: String(what).slice(0, 160), at: new Date().toISOString() });
    console.warn('SIDI guard blocked:', why, what);
  }

  function formDanger(form, invio) {
    const path = (form.querySelector('[name=path]') || {}).value || '';
    const action = form.getAttribute('action') || '';
    // Pubblica (and the page's annulla approvazione / pubblicazione) post #frm-approva, told apart by
    // the pressed button's dispatch. Only dispatch pubblica, only on its own one-shot allow, never on
    // any other (not Salva's).
    if (form.id === 'frm-approva' || /approvaPTOF/i.test(action)) {
      const d = invio && invio.name === 'dispatch' ? invio.value : '';
      if (form.id === 'frm-approva' && action === '/PTOF/home/approvaPTOF' && d === 'pubblica' && S.allowed.pubblica) {
        S.allowed.pubblica = false;
        return '';
      }
      return 'Pubblica: only COMPILA.pubblica, after their «sì» in the chat';
    }
    if (form.id === 'sceltaContestoMA') {  // Scelta contesto: only ever the istituto comprensivo
      const sel = form.querySelector('select[name=currentContesto]');
      return S.SCUOLA && sel && sel.value === S.SCUOLA ? '' : 'Scelta contesto only for the school set (' + (S.SCUOLA || 'none') + ')';
    }
    // Piano di formazione opens a row by building an anonymous <form> that POSTs the token and the
    // row's hidden id to /PTOF/<area>/dettaglio/<page>. Allow exactly that: no id, a dettaglio
    // action, only hidden inputs, nothing that deletes.
    if (!form.id && /^\/PTOF\/[a-z-]+\/dettaglio\//.test(action) && !BAD_PATH.test(action)
      && [...form.elements].every((e) => e.type === 'hidden')) return '';
    if (form.__sidiOk) return '';
    // the scheda opens (SIDI.allow('aggiungi')): a new record (…/0) or the saved one named (…/<id>),
    // never /elimina, never /salva
    if (S.allowed.aggiungi && form.id === 'frmAttivitaVoce' && new RegExp('/attivita-voce/[\\w/-]*/' + schedaId() + '$').test(action)
      && !DELETES.test(action)) {
      S.allowed.aggiungi = false;
      form.__sidiOk = true;
      return '';
    }
    // compila.js's Salva (SIDI.allow('salva')): one save form, the first submitted after the
    // allow, as long as it neither deletes nor imports; the allow is spent on it.
    if (S.allowed.salva && !['frm', 'frmDettaglio'].includes(form.id) && !DELETES.test(path + ' ' + action)) {
      S.allowed.salva = false;
      form.__sidiOk = true;
      // the page navigates away on the submit: the record survives in sessionStorage
      try {
        const st = JSON.parse(sessionStorage.sidiSalvati || '[]');
        st.push({ form: form.id || action, at: new Date().toISOString(), pagina: S.inCompilazione || null });
        sessionStorage.sidiSalvati = JSON.stringify(st.slice(-200));
        sessionStorage.removeItem('ptofAnteprimaScaricata');   // compila.js's preview: stale after a save
      } catch (e) { /* no storage */ }
      return '';
    }
    if (!['frm', 'frmDettaglio'].includes(form.id)) return 'form #' + (form.id || '?') + ' (a save)';
    if (/generaPdf/.test(path)) return S.allowed.pdf ? '' : 'Genera PDF needs SIDI.allow("pdf")';
    // Gestisci piano's «Scarica Anteprima» (#frm, path home/storico-piano/download/anteprima): the
    // PTOF as it would be published, a download; only through COMPILA.anteprima, one at a time
    if (ANTEPRIMA.test(path)) return S.allowed.anteprima ? '' : 'Scarica Anteprima: only COMPILA.anteprima()';
    if (/storico-piano\/download/.test(path)) return S.allowed.zip ? '' : 'zip needs SIDI.allow("zip")';
    if (BAD_PATH.test(path) || BAD_PATH.test(action)) return 'path ' + (path || action);
    return '';
  }

  if (!window.__sidiGuard) {
    window.__sidiGuard = true;
    const nativeSubmit = HTMLFormElement.prototype.submit;
    HTMLFormElement.prototype.submit = function () {
      const why = formDanger(this);
      if (why) return stop(why, 'submit #' + this.id);
      const path = (this.querySelector('[name=path]') || {}).value || '';
      if (/generaPdf/.test(path)) S.allowed.pdf = false;
      if (ANTEPRIMA.test(path)) S.allowed.anteprima = false;
      else if (/storico-piano\/download/.test(path)) S.allowed.zip = false;
      return nativeSubmit.call(this);
    };
    HTMLFormElement.prototype.requestSubmit = function () { this.submit(); };
    window.addEventListener('submit', (e) => {
      const why = formDanger(e.target, e.submitter);
      if (why) { e.preventDefault(); e.stopImmediatePropagation(); stop(why, 'submit event'); }
    }, true);
    window.addEventListener('click', (e) => {
      const el = e.target.closest && e.target.closest('a, button, input[type=button], input[type=submit]');
      const why = danger(el);
      if (why) { e.preventDefault(); e.stopImmediatePropagation(); stop(why, el.outerHTML); return; }
      spendi(el);
    }, true);
    window.fetch = (u) => { stop('fetch', u); return Promise.reject(new Error('SIDI guard: no fetch')); };
    const open = XMLHttpRequest.prototype.open;
    XMLHttpRequest.prototype.open = function (m, u) { this.__sidiUrl = m + ' ' + u; return open.apply(this, arguments); };
    // One exception, the page's own and only during the one Salva the plan armed (allow 'salva', or
    // the rehearsal's salvaProva): curricolo/03's Salva first posts every plesso's quadro orario form
    // by XHR, then submits the page (no other way to save a quadro).
    const send = XMLHttpRequest.prototype.send;
    const QUADRI = /^POST (https?:\/\/[^/]+)?\/PTOF\/curricolo\/dettaglio\/quadri\/03\/[A-Z0-9]{10}\/salva(Primaria|Secondaria)?$/;
    XMLHttpRequest.prototype.send = function () {
      if ((S.allowed.salva || S.allowed.salvaProva) && QUADRI.test(this.__sidiUrl || '')) return send.apply(this, arguments);
      stop('XHR', this.__sidiUrl); this.abort();
    };
  }

  // SIDI.allow('aggiungi') is compila.js's too (COMPILA.apriScheda): one new scheda attività.
  // SIDI.allow('salva') is compila.js's, in the head teacher's run (CLAUDE.md, "The new goal"): one Salva
  // button and one save submit, then closed again. Never for Pulisci, Importa, Elimina or Procedi.
  // Every save the allow let through in this tab, newest last (compila.js's run reads it back on
  // the page Salva reloads to).
  S.salvati = () => { try { return JSON.parse(sessionStorage.sidiSalvati || '[]'); } catch (e) { return []; } };
  S.allow = (kind) => {
    // publishing is armed only by COMPILA.pubblica, with their words; a panel only by SIDI.pannello
    if (/^(pubblica|approva|pannello)/.test(kind)) return 'refused: ' + kind + ' is armed by COMPILA.pubblica / SIDI.pannello only';
    S.allowed[kind] = true;
    return 'next ' + kind + ' allowed';
  };
  // Gestisci piano: show its «GENERA PTOF» (formato) or «APPROVA E PUBBLICA» (approva) panel. The
  // link only toggles the page's panels; the guard lets exactly that one click through.
  S.pannello = (nome) => {
    if (!['formato', 'approva'].includes(nome)) return 'no panel ' + nome + ': formato or approva';
    const a = document.querySelector('a[data-show="' + nome + '"]');
    if (!a) return 'no ' + nome + ' panel here: SIDI.go("home/gestione") first';
    if (a.hasAttribute('disabled')) return 'the ' + nome + ' panel is disabled on this page';
    S.allowed.pannello = nome;
    a.click();
    S.allowed.pannello = false;
    return 'showing the ' + nome + ' panel';
  };

  // <solo-mappa> sidi_paste.py --crawl-session drops this block: not needed to crawl.
  // Genera PDF for one area, from the home. Needs SIDI.allow('pdf') first (the maintainer's OK, each time):
  // the guard lets one download through and closes again. The file lands in ~/Downloads under
  // S.AREE[area].file; then  python3 portale/pdf_check.py save  (it waits for the download).
  // On 5 December 2026 it changed nothing on the portal: compare SIDI.home() before and after.
  S.pdf = (area) => {
    const a = S.AREE[area];
    if (!a || !a.pdf) return 'no Genera PDF for ' + area + ' (areas: ' + Object.keys(S.AREE).join(', ') + ')';
    if (!S.allowed.pdf) return 'needs SIDI.allow("pdf") first, with the maintainer\'s OK';
    const b = document.querySelector('[class*=' + a.pdf + ']');
    if (!b) return 'Genera PDF is on the home: SIDI.go("home") first';
    const prima = S.home();
    b.click();
    return { generando: a.file, statoPrima: prima };
  };

  // Save the manual open in this tab (Documenti, manuali, FAQ: the click shows it inline). Needs
  // SIDI.allow('documento') on this page load (the maintainer's OK, each time); one file, then closes again.
  S.salvaPdf = () => {
    if (document.contentType !== 'application/pdf') return 'not a PDF tab: on ' + S.DOCUMENTI.pagina + ' SIDI.allow("documento"), then click the manual';
    if (!S.allowed.documento) return 'needs SIDI.allow("documento") first, with the maintainer\'s OK';
    const a = document.createElement('a');
    a.href = location.href;
    a.download = decodeURIComponent((location.pathname.split('/').find((x) => /\.pdf$/i.test(x)) || 'documento.pdf').replace(/\+/g, ' '));
    document.body.appendChild(a);
    a.click();
    a.remove();
    S.allowed.documento = false;
    return 'saving "' + a.download + '" to ~/Downloads: then python3 portale/pdf_check.py save --as <name>';
  };

  // </solo-mappa>
  // ---- Moving around -------------------------------------------------------------------------

  // Scelta contesto (the page after sign-in, and after "Cambia profilo"): pick the school set and
  // press Seleziona. Claude does this, not the maintainer. It only chooses the school; it writes nothing.
  S.scegli = () => {
    const form = document.querySelector('#sceltaContestoMA');
    if (!form) return 'not on Scelta contesto: ' + location.pathname;
    if (!S.SCUOLA) return 'no school set: run the loader (sidi_paste.py --carica)';
    const sel = form.querySelector('select[name=currentContesto]');
    if (![...sel.options].some((o) => o.value === S.SCUOLA)) return S.SCUOLA + ' is not in the list';
    sel.value = S.SCUOLA;
    form.submit();
    return 'choosing ' + S.SCUOLA + ': wait 2 s';
  };

  S.go = (path) => {
    if (path === 'home/storico-piano') {  // a button with its own handler, not a data-path link
      const b = document.querySelector('.btn-storico-piano');
      if (!b) return 'Storico piano is on the home page: SIDI.go("home") first';
      b.click();
      return 'going to Storico piano: wait 2 s';
    }
    const link = [...document.querySelectorAll('a[data-path]')]
      .find((a) => a.dataset.path === path && !danger(a));
    if (!link) {  // a page's link is only in its own area's side menu
      const area = path.split('/')[0];
      return path.includes('/') && area !== 'home' ? 'not in this menu: SIDI.go("' + area + '") first'
        : 'no safe menu link to ' + path + ' on this page';
    }
    link.click();
    return 'going to ' + path + ': wait 2 s';
  };

  // One open per page load: #frmDettaglio keeps hidden inputs from an earlier click, which once
  // opened the wrong PNRR project. Go back to the list page (a fresh load) before the next one.
  // attr is a data- name ('attivita' -> [data-attivita="30"]) or, for lists whose rows carry a
  // hidden <input name=item> instead (Piano di formazione), a class: SIDI.open('.btn-dettaglio-pfpd', 3).
  S.open = (attr, value) => {
    if (window.__sidiOpened) return 'already opened a detail on this page load: SIDI.go() to the list first';
    // value: the record's id; for a class (attr '.x'), its hidden item, '#n' (the n-th such link, when
    // the rows carry no id: the plan's record words then check the row), or {data attrs} all matching
    const links = attr.startsWith('.') ? [...document.querySelectorAll('a' + attr)] : [];
    const el = typeof value === 'object' && value
      ? (attr.startsWith('.') ? links : [...document.querySelectorAll('[data-' + attr + ']')])
          .find((a) => Object.entries(value).every(([k, v]) => a.dataset[k] === String(v)))
      : attr.startsWith('.') && /^#\d+$/.test(String(value)) ? links[+String(value).slice(1) - 1]
      : attr.startsWith('.') ? links.find((a) => (a.querySelector('input[name=item]') || {}).value === String(value))
      : document.querySelector('[data-' + attr + '="' + value + '"]');
    if (!el) return 'no ' + attr + ' ' + JSON.stringify(value) + ' here';
    const why = danger(el);
    if (why) return 'refused: ' + why;
    window.__sidiOpened = true;
    el.click();
    return 'opening ' + attr + ' ' + value + ': wait 2 s';
  };

  // ---- Reading -------------------------------------------------------------------------------

  const SKIP = '.modal, .note-toolbar, .note-codable, script, style, a[data-path], .navbar';
  const QUIET = /^data-(toggle|target|dismiss|original-title|parent|placement|path)$/;
  const dataAttrs = (el) => [...el.attributes].filter((a) => a.name.startsWith('data-') && !QUIET.test(a.name))
    .map((a) => a.name.slice(5) + '=' + a.value).join(' ');

  // Html of a saved Approfondimento: the hidden apr_<k> input, or data-contenuto on the editor
  // div (the editor is only built when the voce is ticked). As plain text.
  const htmlText = (h) => { const d = document.createElement('div'); d.innerHTML = h || ''; return t(d.textContent); };
  const approfondimento = (li) => {
    const h = li.querySelector('input[name^="apr_"]');
    const e = li.querySelector('[data-contenuto]');
    return htmlText((h && h.value) || (e && e.getAttribute('data-contenuto')) || '');
  };

  // A checklist voce (li.riga-voce, key data-k = GRP|gruppo|n|occorrenza). Kinds, as the pages
  // build them: A = Stato di attuazione select + Approfondimento (required); B = Approfondimento
  // only; C = "Lista attività" only; A+C = both (Internazionalizzazione: the list appears once the
  // voce is saved). Repeatable voci (data-ripetibile, so far only PRT|001|99 Altro) have a
  // "Specificare" text alt_<k> (max 1000). Unticked voci keep their inputs disabled, so the page
  // does not send them (JBoss 512-parameter limit); the ticks travel in input.sel-area as k=stato;…
  function voce(li, { testi = false } = {}) {
    const box = li.querySelector('input.chk-voce');
    const sel = li.querySelector('select');
    const ed = li.querySelector('.note-editable');
    const atv = li.querySelector('.attivita-voce');
    const rows = li.querySelectorAll('.attivita-voce tbody tr').length;
    const alt = li.querySelector('input[name^="alt_"]');
    const v = {
      k: li.dataset.k,
      label: t((li.querySelector('label') || li).textContent).slice(0, 160),
      ticked: !!(box && box.checked),
      tipo: (sel ? 'A' : (li.querySelector('.tendina-voce, input[name^="apr_"]') ? 'B' : '')) + (atv ? (sel ? '+C' : 'C') : ''),
      stato: sel && sel.selectedIndex > 0 ? sel.selectedOptions[0].text : '',
      testo: ed ? t(ed.textContent).length : (li.querySelector('input[name^="apr_"]') ? approfondimento(li).length : null),
      attivita: rows,
      // Lista attività: salvata = the voce is in the database, so Aggiungi attività needs no page
      // save first; ripetibile = "Altro" voci that can be cloned (Aggiungi un'altra voce).
      lista: !!atv,
      salvata: (atv || { dataset: {} }).dataset.salvata === 'true',
      ripetibile: li.dataset.ripetibile === 'true',
      specificare: alt ? alt.value : undefined,
    };
    if (testi && v.ticked) v.approfondimento = approfondimento(li);
    return v;
  }

  function walk(node, out, ctx) {
    for (const c of node.children) {
      if (c.matches(SKIP)) continue;
      const g = c.tagName;
      if (c.matches('li.riga-voce')) {
        const v = voce(c);
        out.push((v.ticked ? '[x] ' : '[ ] ') + v.k + ' ' + v.label + (v.ticked ? ' | ' + v.stato + ' | testo ' + v.testo : ''));
        continue;
      }
      if (c.classList.contains('note-editable')) { out.push('  [testo ' + t(c.textContent).length + ' car.]'); continue; }
      if (/^H[1-6]$|^LEGEND$/.test(g) || c.classList.contains('panel-title')) { out.push('# ' + t(c.textContent).slice(0, 140)); continue; }
      if (g === 'TABLE') out.push('[tabella] ' + t(c.textContent).slice(0, 300));  // then its fields and links
      if (g === 'LABEL' && !c.querySelector('input, select, textarea')) ctx.label = t(c.textContent).slice(0, 110);
      if (g === 'INPUT' && c.type !== 'hidden') {
        const lbl = c.closest('label') ? t(c.closest('label').textContent).slice(0, 110) : ctx.label;
        if (c.type === 'checkbox' || c.type === 'radio') out.push((c.checked ? '[x] ' : '[ ] ') + (c.type === 'radio' ? c.name + '=' + c.value + ' ' : '') + lbl);
        else out.push('[campo] ' + lbl + ' = ' + c.value.slice(0, 60));
      }
      if (g === 'SELECT') out.push('[scelta] ' + ctx.label + ' = ' + (c.selectedIndex > 0 ? c.selectedOptions[0].text : '(vuoto)') + ' {' + [...c.options].map((o) => o.text).join(' / ').slice(0, 160) + '}');
      if (g === 'TEXTAREA') out.push('[area] ' + c.name + ' ' + c.value.length + ' car.');
      if ((g === 'A' || g === 'BUTTON') && dataAttrs(c)) out.push('[link] ' + t(c.textContent).slice(0, 40) + ' ' + dataAttrs(c) + (danger(c) ? ' (blocked)' : ''));
      if (g === 'P' && t(c.textContent).length > 30) out.push('[nota] ' + t(c.textContent).slice(0, 140));
      walk(c, out, ctx);
    }
  }

  S.page = ({ from = '', max = 8000 } = {}) => {
    const out = [];
    walk(main(), out, { label: '' });
    let s = location.pathname + '\n' + out.join('\n');
    const i = from ? s.indexOf(from) : -1;
    if (i > 0) s = s.slice(i);
    return s.slice(0, max);
  };

  S.voci = (opts) => [...main().querySelectorAll('li.riga-voce')].map((li) => voce(li, opts));

  // <solo-mappa> sidi_paste.py --crawl-session drops this block: not needed to crawl.
  // The scheda URL that "Aggiungi attività" (id 0) or a row (id n) would submit to, built the way
  // the page's vaiAllaScheda() does. Only computed: never opened from here (id 0 creates a record).
  S.attivitaUrl = (k, id = 0) => {
    const nn = (Object.entries(S.PAGINE_VOCI).find(([g]) => k.startsWith(g + '|')) || [])[1];
    return nn ? '/PTOF/curricolo/dettaglio/attivita-voce/' + nn.split('/')[1] + '/' + k.split('|').join('/') + '/' + id : '?';
  };

  // The voci with a "Lista attività" on this page: ticked, saved, rows, repeatable, the notice the
  // page shows instead of the button (if any), and the URL Aggiungi would open.
  S.attivita = () => [...main().querySelectorAll('li.riga-voce')].filter((li) => li.querySelector('.attivita-voce')).map((li) => {
    const v = voce(li);
    const a = li.querySelector('.attivita-voce');
    const avviso = a.querySelector('.avviso-salva');
    return { k: v.k, label: v.label.slice(0, 80), ticked: v.ticked, salvata: v.salvata, righe: v.attivita,
      titoli: [...a.querySelectorAll('.righe-attivita tr')].map((r) => t(r.textContent).slice(0, 80)),
      ripetibile: v.ripetibile, avviso: avviso ? t(avviso.textContent) : '',
      aggiungi: a.querySelector('.apri-attivita[data-attivita="0"]') ? S.attivitaUrl(v.k, 0) : '' };
  });

  // This checklist page against S.STATO_5DIC: which ticks were added or removed since 5 December
  // 2026, and which voci now have activities. Run it in the final check (README, step 3).
  S.confronta = (stato) => {
    const vv = S.voci();
    if (!vv.length) return 'no checklist on this page';
    const grp = vv[0].k.split('|')[0];
    const prima = (stato || S.STATO_5DIC)[grp];
    if (!prima) return 'no snapshot for ' + grp;
    const ora = vv.filter((v) => v.ticked).map((v) => v.k.replace(/\|1$/, '').replace(grp + '|', ''));
    return { gruppo: grp, voci: vv.length + (vv.length !== prima.voci ? ' (were ' + prima.voci + ')' : ''),
      spuntatePrima: prima.spuntate.length, spuntateOra: ora.length,
      aggiunte: ora.filter((k) => !prima.spuntate.includes(k)),
      tolte: prima.spuntate.filter((k) => !ora.includes(k)),
      // A and B voci need an Approfondimento once ticked (B = text only: BEN|001|3-6)
      senzaTesto: vv.filter((v) => v.ticked && /^[AB]/.test(v.tipo) && !v.testo).map((v) => v.k),
      senzaStato: vv.filter((v) => v.ticked && v.tipo.startsWith('A') && !v.stato).map((v) => v.k),
      conAttivita: vv.filter((v) => v.attivita).map((v) => v.k + ': ' + v.attivita),
      spuntateSenzaAttivita: vv.filter((v) => v.ticked && v.tipo === 'C' && !v.attivita).map((v) => v.k) };
  };

  // Documenti, manuali, FAQ: the manuals listed (title, its line, file name). Reads only.
  S.documenti = () => [...document.querySelectorAll('a[href*="/sidi-web/documents/"]')].map((a) => ({
    titolo: t(a.textContent), riga: t((a.closest('li, tr, p, div') || a).textContent).slice(0, 120),
    file: decodeURIComponent((a.pathname.split('/').find((x) => /\.pdf$/i.test(x)) || '').replace(/\+/g, ' ')),
  }));

  // </solo-mappa>
  S.links = () => [...main().querySelectorAll('a, button')]
    .filter((b) => dataAttrs(b) && !b.closest('.modal'))
    .map((b) => ({ text: t(b.textContent).slice(0, 50), data: dataAttrs(b), blocked: danger(b) }));

  S.home = () => {
    const s = t(main().innerText);
    const m = (re) => (s.match(re) || [])[1] || '';
    return { triennio: m(/Triennio di riferimento:?\s*([\d -]+?)\s+Anno/i), anno: m(/Anno di Aggiornamento\s*(\S+)/i),
      stato: m(/Stato:?\s*([A-Z ]+?)\s+Versione/), versione: m(/Versione:?\s*(\d+)/) };
  };

  // <solo-mappa> sidi_paste.py --crawl-session drops this block: not needed to crawl.
  S.storico = () => [...main().querySelectorAll('table tbody tr')].map((r) => [...r.cells].map((c) => t(c.textContent)));

  // </solo-mappa>
  // <lite> sidi_paste.py --lite drops from here to </lite>: readers for single pages.
  // An ampliamento initiative (/PTOF/curricolo/dettaglio/ampliamento/<n>). Field names as on the form.
  S.ampliamento = () => {
    const m = main();
    const all = (s) => [...m.querySelectorAll(s)];
    const ticked = (name) => all('input[name="' + name + '"]').filter((c) => c.checked)
      .map((c) => t((c.closest('label') || c.parentElement).textContent).slice(0, 60));
    const val = (n) => (m.querySelector('[name="' + n + '"]') || {}).value || '';
    if (!m.querySelector('[name=titoloAttivita]')) return 'not an ampliamento detail page';
    return {
      id: location.pathname.split('/').pop(),
      titolo: val('titoloAttivita'),
      descrizione: val('desAttivita').length,
      risultatiAttesi: val('desObiettiviForm').length,
      // By text, not by position: the form lists only the 15 objectives ticked on Scelte
      // strategiche and numbers them 1-15 itself, so its 13 is Scelte strategiche's 14 (percorsi
      // individualizzati), its 14 is 15 (premialità), its 15 is 17 (orientamento).
      obiettiviFormativi: all('input[name^="listaObiettiviFormativi"][name$=".checked"]').filter((c) => c.checked)
        .map((c) => (m.querySelector('[name="' + c.name.replace('.checked', '.description') + '"]') || {}).value || '?')
        .map((d) => d.slice(0, 50)),
      coppieRav: all('input[name^="prioritaStrategiche.aree"][name$=".checked"]').filter((c) => c.checked)
        .map((c) => (m.querySelector('[name="' + c.name.replace('.checked', '.numPrtTrg') + '"]') || {}).value),
      metodologie: all('input[id^="chk_MET"]:checked').length,
      raccordoTerritorio: ticked('flagRaccordoTerritorio').join(''),
      reti: ticked('retiCollegate'),
      collegataPdm: ticked('flagCollegataPdm').join(''),
      percorsiPdm: ticked('percorsiCollegati'),
      fondi: ticked('fondiScelti'),
    };
  };

  // ---- Readers learnt on the other areas (5 December 2026) ------------------------------------

  // Every rich text box (Summernote) as text, with its length. Mission e Vision, Aspetti generali…
  S.testi = (max = 400) => [...main().querySelectorAll('.note-editable')]
    .map((e) => ({ car: t(e.textContent).length, testo: t(e.textContent).slice(0, max) }));

  // Files attached to the page ("Eventuale allegato"). Reading the name is safe; the download
  // link (.btn-download) is blocked by the guard.
  S.allegati = () => [...main().querySelectorAll('.pan-file-presente')]
    .filter((p) => p.style.display !== 'none' && t(p.textContent))
    .map((p) => t(p.textContent).replace(/^Allegato:\s*/, ''));

  // Tables as rows of cell texts (lists of reti, training activities, organico, risorse…).
  S.righe = (max = 80) => [...main().querySelectorAll('table')].map((tb) => [...tb.querySelectorAll('tr')]
    .map((r) => [...r.cells].map((c) => t(c.textContent).slice(0, max))).filter((r) => r.join('')));

  // Organizzazione > Modello organizzativo: the funzionigramma. Groups A-E are checkboxes; each
  // row's edit link carries data-cod (group 001-005), data-prg, data-ruo, data-fun, data-cop, data-num.
  S.funzionigramma = () => {
    const m = main();
    const gruppi = [...m.querySelectorAll('input[type=checkbox]')]
      .map((c) => ({ c, l: t((c.closest('label') || c.parentElement).textContent) }))
      .filter((x) => /^[A-E] – /.test(x.l)).map((x) => (x.c.checked ? '[x] ' : '[ ] ') + x.l);
    const righe = [...m.querySelectorAll('[data-ruo]')].map((a) => ({
      gruppo: a.dataset.cod, n: a.dataset.prg, ruolo: t(a.dataset.ruo), unita: a.dataset.num,
      funzioni: t(a.dataset.fun).length, compiti: t(a.dataset.cop).length }));
    return { gruppi, righe };
  };

  // Organizzazione > Modello organizzativo: "Modalità di utilizzo organico dell'autonomia", one
  // block per row (the last one is the empty new row). On 5 December the Classe di concorso select
  // read empty in every block although the summary table showed one.
  S.organico = () => [...main().querySelectorAll('textarea[name=descSint]')].map((ta) => {
    let b = ta;
    while (b.parentElement && b.parentElement.querySelectorAll('textarea[name=descSint]').length === 1) b = b.parentElement;
    const sel = [...b.querySelectorAll('select')].map((x) => (x.selectedIndex > 0 ? x.selectedOptions[0].text : '(vuoto)'));
    const num = [...b.querySelectorAll('input[type=text], input[type=number]')].map((i) => i.value).filter(Boolean);
    const att = [...b.querySelectorAll('input[name$=".checked"]')].filter((c) => c.checked)
      .map((c) => t((c.closest('label') || c.parentElement).textContent) || 'Altro');
    return { tipologia: sel[0], classe: sel[1], unita: num[0] || '', descrizione: ta.value.length, attivita: att };
  }).filter((r) => r.tipologia !== '(vuoto)' || r.unita || r.descrizione);   // drop the Aggiungi dialog's empty template

  // Organizzazione > Reti e convenzioni, detail page (/dettaglio/reti/<n>): text fields
  // (denominazione, Altro texts, link), every ticked box (finalità, risorse, soggetti, ruolo).
  S.rete = () => {
    const m = main();
    return {
      n: location.pathname.split('/').pop(),
      campi: [...m.querySelectorAll('input[type=text]')].map((i) => i.value).filter((v) => v && v !== 'http://'),
      spuntati: [...m.querySelectorAll('input[type=checkbox]:checked, input[type=radio]:checked')]
        .filter((c) => !c.closest('.note-editor, .modal'))
        .map((c) => t((c.closest('label') || c.parentElement).textContent)).filter(Boolean),
      approfondimento: [...m.querySelectorAll('.note-editable')].map((e) => t(e.textContent).length),
    };
  };

  // Organizzazione > Piano di formazione, docenti or ATA, detail page
  // (/dettaglio/formazione-personale or /dettaglio/formazione-ata). Neither form has a field for a
  // RAV pair: campiRav lists any field that looks like one, in case the Ministry adds it.
  S.formazione = () => {
    const m = main();
    const v = (n) => (m.querySelector('[name="' + n + '"]') || {}).value || '';
    const sel = (n) => { const e = m.querySelector('[name="' + n + '"]'); return e && e.selectedIndex > 0 ? e.selectedOptions[0].text : ''; };
    const grp = (g) => [...m.querySelectorAll('input[name^="' + g + '"][name$=".checked"]')].filter((c) => c.checked)
      .map((c) => t((c.closest('label') || c.parentElement).textContent)
        || 'Altro: ' + ((m.querySelector('[name="' + c.name.replace('.checked', '.descr') + '"]') || {}).value || ''));
    if (!m.querySelector('[name=titolo]')) return 'not a Piano di formazione detail page';
    return {
      piano: /formazione-ata/.test(location.pathname) ? 'ATA' : 'docenti',
      item: v('prgAttFor'),
      titolo: v('titolo'),
      descrizione: v('attivitaFormazione').length || sel('ambitoSelected'),  // ATA: a select of ambiti
      tematica: sel('tematica') + (v('tematicaAltro') ? ' [' + v('tematicaAltro') + ']' : ''),
      destinatari: grp('destinatari'),
      modalita: grp('modalitaLavoro'),
      agenzie: v('altroCoinvolto').length,
      scuolaRete: grp('scuolaRete'),
      campiRav: [...m.querySelectorAll('input, select, textarea')].map((e) => e.name).filter((n) => /priorit|trg|rav/i.test(n)),
    };
  };

  // Scuola e contesto > Analisi del contesto: no editor, four blocks of Opportunità / Vincoli shown
  // as text (imported from the RAV). Lengths per block, and the keywords found.
  S.contesto = (parole = ['dispersion', 'disagio', 'abbandon', 'bullismo', 'orientament', 'continuit', 'inclusion', 'frequenza']) => {
    const txt = main().innerText;
    const i = txt.indexOf('Popolazione scolastica');
    if (i < 0) return 'not on Analisi del contesto';
    const corpo = txt.slice(i);
    const blocchi = corpo.split(/\n(?=Popolazione scolastica|Territorio e capitale sociale|Risorse economiche e materiali|Risorse professionali)/)
      .map((p) => ({ blocco: p.split('\n')[0].trim(),
        opportunita: t((p.split('Vincoli:')[0] || '').replace(/^[\s\S]*?Opportunità:/, '')).length,
        vincoli: t((p.split('Vincoli:')[1] || '').split('Conferma cancellazione')[0]).length }));
    const conta = {};
    for (const w of parole) conta[w] = (corpo.match(new RegExp(w, 'gi')) || []).length;
    return { blocchi, parole: conta };
  };

  // Scuola e contesto > Ricognizione attrezzature: ul.elenco-list per group (h5 title); each li is
  // "label <input number>", or for Altro "<input description> <input number>"; Servizi are checkboxes.
  S.attrezzature = () => Object.fromEntries([...main().querySelectorAll('ul.elenco-list')].map((u) => [
    t((u.querySelector('h5') || {}).textContent) || u.id,
    [...u.querySelectorAll('li')].map((li) => {
      const altro = li.querySelector('input.altro');
      const box = li.querySelector('input[type=checkbox]');
      if (box) return (box.checked ? '[x] ' : '[ ] ') + t(li.textContent);
      const num = li.querySelector('input.numbers');
      return (altro ? 'Altro: ' + t(altro.value) : t(li.textContent)) + ' = ' + (num ? num.value : '');
    }).filter((x) => !/^(Altro: )? = $|^Altro:\s+= 0$/.test(x)),   // unused Altro rows
  ]));

  // ---- Readers learnt in the late pass (5 December 2026, night) -------------------------------

  // Checkboxes whose name starts with prefix, with their label; an unlabeled box is "Altro", with
  // the text field next to it. E.g. caselle('rapportoScuolaFamiglia') on Inclusione.
  const altroDi = (c) => {
    let b = c.closest('label') || c.parentElement;
    for (let i = 0; i < 3 && b && !b.querySelector('input[type=text]'); i++) b = b.parentElement;
    const x = b && b.querySelector('input[type=text]');
    return 'Altro: ' + (x ? x.value : '');
  };
  S.caselle = (prefix) => [...main().querySelectorAll('input[type=checkbox][name^="' + prefix + '"]')]
    .map((c) => (c.checked ? '[x] ' : '[ ] ') + (t((c.closest('label') || c.parentElement).textContent) || altroDi(c)));

  // Inclusione detail pages risorseInterne / risorseEsterne (open from curricolo/09 with
  // SIDI.open('action', '/PTOF/curricolo/dettaglio/09/risorseInterne')): every box under its
  // heading. Each group ends with an unlabeled Altro box + text.
  S.risorse = () => {
    const out = {};
    let g = '';
    for (const el of main().querySelectorAll('h1, h2, h3, h4, h5, legend, .panel-title, input[type=checkbox]')) {
      if (el.tagName !== 'INPUT') { g = t(el.textContent); continue; }
      if (el.closest('.modal')) continue;
      (out[g] = out[g] || []).push((el.checked ? '[x] ' : '[ ] ') + (t((el.closest('label') || el.parentElement).textContent) || altroDi(el)));
    }
    return out;
  };

  // Curricolo di Istituto (curricolo/04): the required "Monte ore annuale" of educazione civica,
  // a radio per class (listaCicli[c].listaMonteOre[k].flgMntMag33: N = 33 ore, S = Più di 33 ore).
  S.monteOre = () => [...main().querySelectorAll('input[type=hidden][name$=".numAnnCor"]')]
    .filter((h) => /listaMonteOre/.test(h.name)).map((h) => {
      const base = h.name.replace('.numAnnCor', '');
      const r = main().querySelector('input[type=radio][name="' + base + '.flgMntMag33"]:checked');
      const ord = (main().querySelector('[name="' + base + '.codOrdScu"]') || {}).value;
      return { ordine: ord, classe: h.value, risposta: !r ? '(vuoto)' : r.value === 'S' ? 'Più di 33 ore' : '33 ore' };
    });

  // PdM percorso detail (scelte-strategiche/dettaglio/percorsopdm/04/<n>): the obiettivi di
  // processo. The page lists only the ones linked to the percorso: no checkbox, a hidden
  // flgChecked=S and a trash icon (a.eliminaObiettivo: page-only until Salva). After "Importa
  // obiettivi dal RAV" (never pressed; GET ajax/rav/obiettiviProcesso/<n>) the RAV's other
  // objectives would appear as unticked checkboxes. orig = text from the RAV (flagIsOrig).
  S.obiettiviPdm = () => [...main().querySelectorAll('tbody.elenco-obiettivi tr')].map((tr) => {
    const a = tr.querySelector('.btn-modifica-obiettivo') || { dataset: {} };
    const val = (n) => (tr.querySelector('input[name$=".' + n + '"]') || {}).value;
    const cb = tr.querySelector('input[type=checkbox][name$=".flgChecked"]');
    const panel = tr.closest('.panel');
    return { area: a.dataset.codarearav,
      areaNome: S.AREE_PROCESSO[a.dataset.codarearav] || (panel ? t((panel.querySelector('.panel-title') || {}).textContent).replace(/\s*\d+$/, '') : ''),
      n: a.dataset.numobiettivo, orig: val('flagIsOrig') === 'true', eliminato: val('flagIsEliminato') === 'true',
      collegato: cb ? cb.checked : val('flgChecked') === 'S', testo: t(val('desObiUtente') || tr.textContent).slice(0, 90) };
  }).filter((o) => o.testo);

  // </lite>

  // Checked live on 5 December 2026, night (all matched mappa-sidi.md, guard blocked nothing):
  //   Inclusione (09)        voci 53 (A 51, C 2: 003|11, 004|10), 18 ticked, confronta: no change;
  //                          caselle('rapportoScuolaFamiglia'): 2 of 3 ticked (progetti di inclusione,
  //                          comunità educante), Altro empty
  //   risorseInterne         sostegno 4/4 and curricolari 4/4 ticked, AEC 0/2 and assistenti alla
  //                          comunicazione 0/2 (+ Altro), ATA 1/2 (assistenza alunni disabili)
  //   Continuità (16)        voci 63 (A 54, C 9), 16 ticked, no activity, no voce saved
  //   Internazionalizz. (17) voci 7, all A+C; 001|2 and 001|99 ticked and saved (Presente a regime,
  //                          235 and 282 car.): their Aggiungi attività is live; the other 5 show
  //                          the "monitoraggio attuativo" avviso instead of the button
  //   Benessere (19)         voci 69 (A 48, B 4: 001|3-6, C 17), 9 ticked with text (B 001|5 612,
  //                          001|6 144 car.), 17 Lista attività, none saved, no activity
  //   Territorio (20)        voci 4, all C, none ticked; 001|99 repeatable, Specificare empty
  //   Curricolo (04)         monteOre: 33 ore for EE 1-5 and MM 1-3
  //   PdM percorso 1         obiettiviPdm: 12 rows, 6 orig (RAV), all collegato, none eliminato,
  //                          in all 7 aree di processo (31-37)
  if (/Sessione scaduta/.test(document.title)) return 'Sessione scaduta: navigate to ' + S.LOGIN + ', then ' + S.URL + ' and SIDI.scegli(); ask the maintainer only if it shows the IAM login';
  return 'SIDI ready on ' + location.pathname + (S.blocked.length ? ' (' + S.blocked.length + ' blocked)' : '');
})();
