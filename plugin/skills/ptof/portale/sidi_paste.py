#!/usr/bin/env python3
"""Print sidi.js ready to paste into the browser pane (javascript_tool), without comments.

    python3 portale/sidi_paste.py            print the install function
    python3 portale/sidi_paste.py --check    also run `node --check` on it (if node is installed)
    python3 portale/sidi_paste.py --lite     leave out the single-page readers (between the
                                             <lite> and </lite> comments in sidi.js); combines
                                             with --check
    python3 portale/sidi_paste.py --crawl    print crawl.js instead, after an
                                             eval(sessionStorage.sidiJs); line (paste it after
                                             sidi.js: crawl.js needs SIDI.danger); with --check
    python3 portale/sidi_paste.py --compila  print compila.js (the filler), after the evals of
                                             sidi.js and crawl.js it needs; with --check
    python3 portale/sidi_paste.py --dove     print dove.js: where the pane is (IAM login, failed
                                             sign-in, Scelta contesto, Sessione scaduta, PTOF)
                                             and what to do next. Read-only; safe on any page,
                                             unlike sidi.js. Run it first, and after every
                                             "signed in"
    python3 portale/sidi_paste.py --crawl-session
                                             the smallest sidi.js that crawl.js needs: --lite,
                                             and without the <solo-mappa> blocks (the data
                                             tables PAGINE, SCRIVONO, GUIDA …, pdf, documenti,
                                             attivita, confronta, storico). Guard, scegli, go,
                                             open, home, page, links and voci stay. With --check

    python3 portale/sidi_paste.py --carica   the head teacher's run (impresa-in-un-minuto's way): the short
                                             loader to run at every page load. It checks the three
                                             scripts kept in the page's localStorage byte for byte
                                             (sha256) and runs them, in order, only if all match:
                                             «pronto». Otherwise «manca: sidi, compila» and nothing
                                             runs: send those with --salva, then --carica again
    python3 portale/sidi_paste.py --salva NAME
                                             one call that keeps NAME (sidi: the --lite cut; crawl;
                                             compila) in localStorage under ptof:NAME. Each is under
                                             PEZZO_MAX characters, one call. Survives page loads,
                                             new tabs and new sessions: sent once per version

Why: the pane has no access to local files, so sidi.js has to be pasted as text at the start of
every portal session (and again whenever the file changes mid-session). The header comments are
for people, not for the page; dropping them makes the paste about a third shorter. Only whole-line
comments and end-of-line comments preceded by two spaces are removed, which never occur inside
the file's strings or regexes (URLs and paths there have no "  // ").
--lite: the full paste is about 35,600 characters, and every character goes through one tool
call. When a session only needs the guard, scegli, go/open, home, page, voci, attivita and
confronta (a check, a download from Documenti), paste the lite one (about 26,500): the guard and
all the data are the same. On 5 December 2026 the same cut was made by hand for the Guida download.
--crawl-session: on the evening of 5 December 2026 a crawl session pasted sidi.js cut by hand to
about 11,000 characters (the data tables emptied, the single-purpose helpers dropped); this mode
makes that cut from markers, so it is the same every time. The guard does not use the tables.
After pasting: the copy in sessionStorage is what every later  eval(sessionStorage.sidiJs);  uses.
If the guard changed, navigate once (SIDI.go) so the new guard is the one armed.
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import scuola  # noqa: E402  (the school's codice: the loader writes it to the page before sidi.js runs)
ORIGINE = "https://miurjb18.pubblica.istruzione.it"   # the PTOF app (dove.js: PTOF); SIDI itself is sidi.pubblica…
PEZZI = {"sidi": ("sidi.js", ("--lite",)), "crawl": ("crawl.js", ()), "compila": ("compila.js", ())}
PEZZO_MAX = 40000   # a pane call: impresa-in-un-minuto keeps each under about 40 KB


def sorgente(argv):
    return HERE / ("compila.js" if "--compila" in argv else "crawl.js" if "--crawl" in argv
                   else "dove.js" if "--dove" in argv else "sidi.js")   # --crawl-session is sidi.js


def stripped(argv=None, prefisso=True):
    """The script for the page, comments out. prefisso: crawl.js and compila.js begin with the
    evals of the scripts they need (the hand paste); the stored copies don't (--carica runs them
    in order)."""
    argv = sys.argv if argv is None else argv
    text = sorgente(argv).read_text()
    body = text[text.index("(function install"):] if "(function install" in text else text
    if "--lite" in argv or "--crawl-session" in argv:
        start, end = body.index("// <lite>"), body.index("// </lite>")
        body = body[:start] + body[end:]
    if "--crawl-session" in argv:
        body = re.sub(r"// <solo-mappa>.*?// </solo-mappa>", "", body, flags=re.S)
    if prefisso and sorgente(argv).name == "sidi.js":   # the hand paste: the school first
        scuola.richiedi()
        body = f"localStorage.setItem('ptof:scuola', {json.dumps(scuola.codice())});\n" + body
    if prefisso and "--crawl" in argv:   # crawl.js needs the guard of sidi.js in this page load
        body = "eval(sessionStorage.sidiJs);\n" + body
    if prefisso and "--compila" in argv:   # compila.js needs the guard and SIDI.identita (crawl.js)
        body = "eval(sessionStorage.sidiJs); eval(sessionStorage.sidiCrawlJs);\n" + body
    out = []
    for line in body.splitlines():
        if line.lstrip().startswith("//"):
            continue
        line = re.sub(r"\s{2,}// .*$", "", line).rstrip()
        if line:
            out.append(line)
    return "\n".join(out) + "\n"


def pezzo(nome):
    """The text kept under ptof:<nome>: what --carica checks and runs."""
    src, flag = PEZZI[nome]
    return stripped(["--" + src[:-3], *flag] if nome != "sidi" else list(flag), prefisso=False)


def sha(testo):
    return hashlib.sha256(testo.encode()).hexdigest()


def salva(nome):
    """One call: keep the piece in the page's localStorage, and say its length and sha256 as the
    page holds them (the run compares with --carica, not with this)."""
    js = (f"localStorage.setItem({json.dumps('ptof:' + nome)}, {json.dumps(pezzo(nome))});\n"
          f"'salvato ptof:{nome} (' + localStorage.getItem({json.dumps('ptof:' + nome)}).length + ' caratteri)'\n")
    if len(js) > PEZZO_MAX:
        sys.exit(f"--salva {nome}: {len(js)} characters, over one call's {PEZZO_MAX}: cut the script")
    return js


def carica(origine=ORIGINE):
    """The loader: on SIDI's origin only, every piece checked by sha256, then run in order."""
    scuola.richiedi()   # the page needs the school's codice before sidi.js runs
    want = {n: sha(pezzo(n)) for n in PEZZI}
    return ("(async () => {\n"
            f"  if (location.origin !== {json.dumps(origine)}) return 'non sono su SIDI: ' + location.origin;\n"
            f"  localStorage.setItem('ptof:scuola', {json.dumps(scuola.codice())});\n"
            "  const sha = async (s) => s === null ? null : Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s)))).map((b) => b.toString(16).padStart(2, '0')).join('');\n"
            f"  const want = {json.dumps(want)};\n"
            "  const manca = [];\n"
            "  for (const [k, v] of Object.entries(want)) if (await sha(localStorage.getItem('ptof:' + k)) !== v) manca.push(k);\n"
            "  if (manca.length) return 'manca: ' + manca.join(', ');\n"
            "  for (const k of Object.keys(want)) (0, eval)(localStorage.getItem('ptof:' + k));\n"
            "  return window.SIDI && window.COMPILA ? 'pronto' : 'caricati, ma SIDI o COMPILA mancano';\n"
            "})()\n")


def main():
    if "--carica" in sys.argv:
        sys.stdout.write(carica())
        return
    if "--salva" in sys.argv:
        i = sys.argv.index("--salva")
        nome = sys.argv[i + 1] if i + 1 < len(sys.argv) else ""
        if nome not in PEZZI:
            sys.exit("--salva wants one of: " + ", ".join(PEZZI))
        sys.stdout.write(salva(nome))
        return
    js = stripped()
    if "--check" in sys.argv:
        node = shutil.which("node")
        if not node:
            sys.exit("node not found: cannot check")
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
            f.write(js)
        r = subprocess.run([node, "--check", f.name], capture_output=True, text=True)
        if r.returncode:
            sys.exit("stripped sidi.js does not parse:\n" + r.stderr)
        print(f"ok: {len(js)} characters ({sorgente(sys.argv).name} is {len(sorgente(sys.argv).read_text())})", file=sys.stderr)
    sys.stdout.write(js)


if __name__ == "__main__":
    main()
