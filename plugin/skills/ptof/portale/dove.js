// dove.js: where the browser pane is, and what to do next. Read-only, installs nothing, works on
// any page (the IAM login, SIDI, the PTOF). Paste it whole as one javascript_tool call:
//     python3 portale/sidi_paste.py --dove
// Run it at the start of every portal session and again each time the user says "signed in":
// on 5 December 2026 the first "signed in" was a failed login ("Username e/o Password errati").
// Never load sidi.js on the IAM page: its guard blocks form submits, which would block the login.
// The URL comes back without its query (?token=…, ?goto=…), so nothing of the session is copied.
// On Scelta contesto it also lists the codes offered (`contesti`): discovery reads a new school's
// codice there (scopri.py nuova). The option's text is a code too, never a name (seen live, 7
// December 2026: a plesso's text is another code, the istituto's equals its codice).
(() => {
  const PTOF = 'https://miurjb18.pubblica.istruzione.it/PTOF/';
  const SIDI_HOME = 'https://sidi.pubblica.istruzione.it/sidi-web/';
  const u = location.href;
  const testo = document.body ? document.body.innerText : '';
  const stato =
    /iam\.pubblica\.istruzione\.it/.test(u) ? (/Username e\/o Password errati/i.test(testo) ? 'iam-errore' : 'iam-login')
    : /Sessione scaduta/i.test(document.title + ' ' + testo.slice(0, 400)) ? 'sessione-scaduta'
    : document.querySelector('#sceltaContestoMA') ? 'scelta-contesto'
    : u.startsWith(PTOF) ? 'ptof'
    : u.startsWith(SIDI_HOME) ? 'sidi-home'
    : 'altro';
  const poi = {
    'iam-login': 'the ministry login: leave the browser here (shown, if it is hidden) and ask the user to sign in; '
      + 'when they say they have, run dove.js again before anything else',
    'iam-errore': 'the sign-in failed ("Username e/o Password errati"); the page lost its goto. Navigate to ' + PTOF
      + ' (it comes back to the login with goto), then ask the user to try again',
    'sessione-scaduta': 'navigate to ' + SIDI_HOME + ', then to ' + PTOF + ', then SIDI.scegli(); ask the user only at the IAM login',
    // the loader (sidi_paste.py --carica) checks every byte of what it runs; the sessionStorage copies
    // are a mapping session's only (sidi.js's step-by-step)
    'scelta-contesto': (window.SIDI ? '' : sessionStorage.sidiJs ? 'eval(sessionStorage.sidiJs);' : 'run the loader (sidi_paste.py --carica),')
      + ' then SIDI.scegli() and wait 2 s',
    'ptof': window.SIDI ? 'SIDI is installed on this page load'
      : sessionStorage.sidiJs ? 'eval(sessionStorage.sidiJs);' + (sessionStorage.sidiCrawlJs ? ' eval(sessionStorage.sidiCrawlJs);' : '') + ' then go on'
      : 'run the loader (sidi_paste.py --carica), then go on',
    'sidi-home': 'signed in to SIDI: navigate to ' + PTOF + ' (it lands on Scelta contesto)',
    'altro': 'not the portal: navigate to ' + PTOF,
  };
  return {
    stato, poi: poi[stato], url: u.split(/[?#]/)[0], titolo: document.title.slice(0, 80),
    sidi: !!window.SIDI, copie: { sidiJs: !!sessionStorage.sidiJs, crawlJs: !!sessionStorage.sidiCrawlJs },
    catalogo: Object.keys(localStorage).filter((k) => k.startsWith('catalogo:')).length,
    // Scelta contesto: the codes the user can choose (scopri.py nuova CODICE "NOME" for a new school)
    contesti: stato === 'scelta-contesto'
      ? [...document.querySelectorAll('#sceltaContestoMA select[name=currentContesto] option')]
        .filter((o) => o.value).map((o) => ({ codice: o.value, nome: o.textContent.replace(/\s+/g, ' ').trim() }))
      : undefined,
  };
})();
