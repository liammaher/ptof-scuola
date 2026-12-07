#!/usr/bin/env python3
"""Keep and check the PDFs the PTOF portal's "Genera PDF" makes.

    python3 portale/pdf_check.py save              wait (up to 90 s) for the PDF Genera PDF is
                                                   downloading, then move the newest PDF in
                                                   ~/Downloads (last 15 min) to
                                                   materiale/pdf-portale/<date>-<area>.pdf
    python3 portale/pdf_check.py save --as NAME    the same for a manual from Documenti, manuali,
                                                   FAQ (SIDI.salvaPdf): materiale/pdf-portale/NAME.pdf
    python3 portale/pdf_check.py check FILE.pdf    index, RAV links, empty PdM fields, keywords
    python3 portale/pdf_check.py table             keyword counts per area (newest PDF of each),
                                                   as a Markdown table for the map and the report
    python3 portale/pdf_check.py anteprima PIANO [--file F] [--dopo ISO] [--out DIR]
                                                   the head teacher's run, before their «sì» to Pubblica: wait
                                                   for the «Scarica Anteprima» download (COMPILA.anteprima;
                                                   newest .pdf or .zip in ~/Downloads after --dopo, else
                                                   the last 15 min), copy it to DIR (default: here) as
                                                   anteprima-ptof-<date>.pdf, and look in it for the four
                                                   areas and every text the plan writes (piano.json).
                                                   Exit 0 ok, 1 stop (an area missing or a text cut), 2 no file,
                                                   3 copied but not checked (no tool reads a PDF here)

What we learnt (5 December 2026, all four areas):
- Genera PDF downloads one file per area to ~/Downloads, named "LA SCUOLA E IL SUO CONTESTO.pdf"
  (16 pages), "LE SCELTE STRATEGICHE.pdf" (31), "L'OFFERTA FORMATIVA.pdf" (129) and
  "Organizzazione.pdf" (46). Monitoraggio has no button. It took a few seconds each, and changed
  nothing on the portal (state, version and Storico piano were the same afterwards).
- Generate one area at a time and run `save` after each: `save` takes the newest file, and
  two downloads in flight would be filed under the wrong area.
- The PDF is watermarked "PTOF NON PUBBLICATO" diagonally; text extraction scatters its letters
  as lines or words of 1-3 capitals ("PT", "O", "LIC"). They are dropped before counting.
- It prints only what is ticked or linked. Unticked items and empty groups vanish, so it shows
  what the document says, never what is missing: gaps come from the map (sidi.js), not from here.
- An ampliamento initiative linked to a RAV pair prints "Priorità desunte dal RAV collegate";
  its obiettivi print under "Obiettivi formativi prioritari del PTOF collegati".
- An empty field still prints its heading: in Scelte strategiche "Motivazione percorsi scelti" is
  followed directly by "Percorso n° 1", and a percorso's "Priorità e traguardo a cui il percorso è
  collegato" directly by "Obiettivi di processo". `check` reports these (EMPTY_AFTER).
- The manuals on Documenti, manuali, FAQ are different: a click opens the PDF inline in the pane
  (Chrome's viewer, a closed shadow root: get_page_text and the network body are empty), so
  nothing lands in ~/Downloads. SIDI.salvaPdf() saves it with a same-origin download link; Chrome
  names it like the URL ("Guida Operativa PTOF 2025-2028-2.0 (1).pdf"). Then `save --as`.
  The links need the SIDI login: a HEAD from the shell gets a 302 to the IAM login, so the size is
  known only after the download (Guida Operativa v2.0: 7,098,365 bytes, 116 pages).
- The preview check (`anteprima`) reads the text with pdftotext -raw, or on a Mac without it with
  PDFKit through osascript (both in reading order), -raw (reading order: a table cell's text
  stays together, where -layout interleaves the columns) and drops each page's header (area,
  section, "PTOF 2025 - 2028"), footer ("109 IC … - <codice meccanografico>") and the spaced-out
  watermark, which otherwise split a text across a page break. On the four area PDFs of 5
  December 2026, of the 165 texts saved in the page copies, 157 print whole with pdftotext and 156
  with PDFKit (which reads some tables' cells in another order), and none reads as cut with either;
  the others are not printed: approfondimenti of unticked voci, the ed. civica obiettivi and the
  PNRR projects, which print only once ticked or published.
Needs pdftotext (poppler).
"""
import html
import json
import os
import re
import shutil
import tempfile
import zipfile
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scuola  # noqa: E402

# the school's folder (attuale.py reads its PDFs there), not the installed plugin's: with no school
# found scuola.py answers the engine's own folder, this repository for the head teacher's
REPO = scuola.RADICE
OUT = REPO / "materiale" / "pdf-portale"
DOWNLOADS = Path.home() / "Downloads"

AREE = {  # title the portal gives the file -> slug
    "SCUOLA E CONTESTO": "scuola-contesto",
    "LA SCUOLA E IL SUO CONTESTO": "scuola-contesto",  # the real file name (5 Dec 2026)
    "LE SCELTE STRATEGICHE": "scelte-strategiche",
    "L'OFFERTA FORMATIVA": "offerta-formativa",
    "L'ORGANIZZAZIONE": "organizzazione",
    "ORGANIZZAZIONE": "organizzazione",  # the real file name is "Organizzazione.pdf" (5 Dec 2026)
    "MONITORAGGIO": "monitoraggio",
}

MARKERS = {
    "initiatives linked to a RAV pair": "Priorità desunte dal RAV collegate",
    "blocks with obiettivi formativi": "Obiettivi formativi prioritari del PTOF collegati",
}

# A heading followed directly by the next one means the field between them is empty.
EMPTY_AFTER = [
    ("Motivazione percorsi scelti", "Percorso n°"),
    ("Priorità e traguardo a cui il percorso è collegato", "Obiettivi di processo"),
]

ORDER = ["scuola-contesto", "scelte-strategiche", "offerta-formativa", "organizzazione"]
TITLES = {"scuola-contesto": "Scuola e contesto", "scelte-strategiche": "Scelte strategiche",
          "offerta-formativa": "Offerta formativa", "organizzazione": "Organizzazione"}

# The school's keywords (scuola.json «parole_chiave»).
sys.path.insert(0, str(Path(__file__).resolve().parent))
import scuola  # noqa: E402
KEYWORDS = scuola.fatti().get("parole_chiave", [])


def save(wait=90, name=None):
    """Wait for the download to finish (no .crdownload/.download/.part left, size steady), then file it."""
    cutoff = time.time() - 15 * 60
    deadline = time.time() + wait
    while True:
        busy = [p for p in DOWNLOADS.iterdir() if p.suffix in (".crdownload", ".download", ".part")]
        pdfs = sorted((p for p in DOWNLOADS.glob("*.pdf") if p.stat().st_mtime > cutoff),
                      key=lambda p: p.stat().st_mtime, reverse=True)
        if pdfs and not busy:
            size = pdfs[0].stat().st_size
            time.sleep(1.5)
            if pdfs[0].exists() and pdfs[0].stat().st_size == size:
                break
        if time.time() > deadline:
            sys.exit("No finished PDF in ~/Downloads from the last 15 minutes.")
        time.sleep(2)
    src = pdfs[0]
    slug = AREE.get(src.stem.upper().replace("’", "'"), re.sub(r"[^a-z0-9]+", "-", src.stem.lower()).strip("-"))
    OUT.mkdir(parents=True, exist_ok=True)
    dest = OUT / (f"{name}.pdf" if name else f"{date.today().isoformat()}-{slug}.pdf")
    if dest.exists():
        sys.exit(f"{dest.relative_to(REPO)} already exists: not overwritten ({src} left in place).")
    shutil.move(str(src), dest)
    print(dest.relative_to(REPO))


def text(pdf):
    raw = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True,
                         text=True, check=True).stdout
    lines = []
    for line in raw.splitlines():
        line = re.sub(r"^\s*[A-Z]{1,3}\s{2,}|\s{2,}[A-Z]{1,3}\s*$", " ", line)  # watermark at the edges
        line = re.sub(r"^\s*(PT|PU|LIC|[A-Z])\s+(?=[•a-z])", "", line)           # and before a bullet
        if len(line.strip()) > 3:
            lines.append(line.rstrip())
    return lines


def count(flat, k):
    return len(re.findall(r"(?<![a-zà-ù])" + re.escape(k), flat))  # whole word: bullismo != cyberbullismo


def flat_text(pdf):
    return re.sub(r"\s+", " ", " ".join(text(pdf))).lower()


def empty_fields(lines):
    """Headings followed directly by the next heading: the field between them printed empty."""
    found = []
    clean = [l.strip() for l in lines if l.strip()]
    for i, line in enumerate(clean[:-1]):
        for head, nxt in EMPTY_AFTER:
            if line.startswith(head) and clean[i + 1].startswith(nxt):
                found.append(f"{head} (empty, then: {clean[i + 1][:50]})")
    return found


def check(pdf):
    lines = text(pdf)
    flat = re.sub(r"\s+", " ", " ".join(lines)).lower()
    print(f"# {Path(pdf).name}\n")
    print("Index:")
    for line in lines[:40]:
        m = re.match(r"\s*(\d+)\s+(\S.*)", line)
        if m and not m.group(2).startswith("IC "):
            print(f"  p. {m.group(1):>4}  {m.group(2).strip()}")
    print("\nMarkers:")
    for what, marker in MARKERS.items():
        print(f"  {flat.count(marker.lower()):>4}  {what}")
    empty = empty_fields(lines)
    if empty:
        print("\nEmpty fields printed as bare headings:")
        for e in empty:
            print(f"  {e}")
    print("\nKeywords (occurrences in the printed text):")
    for k in KEYWORDS:
        print(f"  {count(flat, k):>4}  {k}")


def table():
    newest = {}
    for slug in ORDER:
        files = sorted(OUT.glob(f"*-{slug}.pdf"))
        if files:
            newest[slug] = files[-1]
    if not newest:
        sys.exit(f"No PDFs in {OUT.relative_to(REPO)}")
    flats = {slug: flat_text(f) for slug, f in newest.items()}
    print("Files: " + ", ".join(f.name for f in newest.values()) + "\n")
    print("| Keyword | " + " | ".join(TITLES[s] for s in newest) + " |")
    print("|---|" + "---|" * len(newest))
    for k in KEYWORDS:
        print(f"| {k} | " + " | ".join(str(count(flats[s], k)) for s in newest) + " |")


# ---- the preview, before their «sì» (the head teacher's run) -------------------------------------------------
# the PTOF's four areas, as a line of their own in the area PDFs' headers (5 December 2026):
# «LA SCUOLA E IL SUO CONTESTO», «Le scelte strategiche», «L'offerta formativa», «Organizzazione»
AREE_ANTEPRIMA = ("La scuola e il suo contesto", "Le scelte strategiche", "L'offerta formativa", "Organizzazione")
TESTI = ("testo", "html", "aggiungi", "cambia", "sostituisci", "obiettivo")   # passi that write words
PAROLE_MIN = 3   # shorter (a date, a number, «Alunni») can't be told apart in a PDF
CAPO = 8          # words at the start and at the end of a text that must print


def parole(s):
    """A text as the words a PDF prints: tags and entities out, lower case, apostrophes as spaces."""
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or "")).lower()
    return re.findall(r"[a-zà-ÿ0-9]+", s)


PIEDE = re.compile(r"^\s*(\d+\s+)?.*-\s*[A-Z]{4}[0-9A-Z]{6}\s*$")   # "109 IC … - <codice meccanografico>"
FILIGRANA = re.compile(r"^\s*[A-Z](\s?[A-Z]){0,3}\s*$")   # "P T O", "L I C" (PDFKit: «PTOF NON PUBBLICATO», taken out)
TESTATA = re.compile(r"^\s*PTOF\s+\d{4}\s*-\s*\d{4}\s*$")          # a page's header ends here
NUMERO = re.compile(r"^\s*\d{1,3}\s*$")                             # PDFKit puts the page number apart

# macOS's own PDFKit, through osascript: every Mac has it, where pdftotext (poppler) is a developer's
PDFKIT = """ObjC.import('PDFKit');
function run(argv) {
  const d = $.PDFDocument.alloc.initWithURL($.NSURL.fileURLWithPath(argv[0]));
  if (!d) return '';
  const out = [];
  for (let i = 0; i < d.pageCount; i++) out.push(ObjC.unwrap(d.pageAtIndex(i).string) || '');
  return out.join('\\f');
}"""


def estrai(pdf):
    """(the PDF's text, pages split by \\f, in reading order; the tool) or (None, None) with neither."""
    if shutil.which("pdftotext"):
        r = subprocess.run(["pdftotext", "-raw", str(pdf), "-"], capture_output=True, text=True, check=True)
        return r.stdout, "pdftotext"
    if sys.platform == "darwin" and shutil.which("osascript"):
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
            f.write(PDFKIT)
        try:
            r = subprocess.run(["osascript", "-l", "JavaScript", f.name, str(Path(pdf).resolve())],
                               capture_output=True, text=True, timeout=120)
        finally:
            os.unlink(f.name)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout, "pdfkit"
    return None, None


def pagine_pulite(raw):
    """Each page of an extracted PDF as (its header's lines, its body's lines): the header is what
    comes before «PTOF 2025 - 2028» in its first five lines (the area, then the section's title), the
    body is the rest with the footer, the page number and the watermark taken out."""
    out = []
    for pg in raw.split("\f"):
        righe = pg.splitlines()
        testa = next((i for i, r in enumerate(righe[:5]) if TESTATA.match(r)), None)
        testata = []
        if testa is not None:
            testata, righe = righe[:testa], righe[testa + 1:]
        piedi = {i for i, r in enumerate(righe) if PIEDE.match(r)}
        piedi |= {j for i in piedi for j in (i - 1, i + 1) if 0 <= j < len(righe) and NUMERO.match(righe[j])}
        out.append(([r for r in testata if r.strip() and not FILIGRANA.match(r)],
                    [r.replace("PTOF NON PUBBLICATO", " ") for i, r in enumerate(righe) if i not in piedi and not FILIGRANA.match(r)]))
    return out


def testo_anteprima(pdf):
    """(raw text, cleaned words as one string, pages, tool): headers, footers and watermark dropped."""
    raw, tool = estrai(pdf)
    if raw is None:
        return None, None, 0, None
    tenute = [r for _, corpo in pagine_pulite(raw) for r in corpo]
    return raw, " " + " ".join(parole(" ".join(tenute))) + " ", len([p for p in raw.split("\f") if p.strip()]), tool


def aree_mancanti(raw):
    """The areas no line of the preview names on its own (an unticked section in Genera PTOF)."""
    righe = {" ".join(parole(r)) for r in raw.splitlines()}
    return [a for a in AREE_ANTEPRIMA if " ".join(parole(a)) not in righe]


def testi_del_piano(piano):
    """[(entry name, field, words)] for every text the plan writes that a PDF can show."""
    try:
        from corsa import nome
    except ImportError:
        nome = lambda e: e.get("chiave", "?")
    out = []
    for e in piano.get("pagine", []):
        if e.get("chiusura"):   # Genera's sections and Pubblica's delibere: not in the document
            continue
        for p in e.get("passi", []):
            if p.get("fa") in TESTI:
                v = p.get("valore")
            elif p.get("fa") == "voce" and p.get("spunta", True):
                v = p.get("approfondimento")
            else:
                continue
            w = parole(v if isinstance(v, str) else "")
            if len(w) >= PAROLE_MIN:
                c = p.get("campo") or {}
                out.append((nome(e), p.get("voce") or c.get("n") or c.get("id") or c.get("l~") or c.get("q~") or "?", w))
    return out


def _intero_in_disordine(w, flat, parole_pdf):
    """The text's words all near its opening, in another order (PDFKit reads a table's cells so):
    90% of them within twice its length after an opening of CAPO words, its last words among them."""
    from collections import Counter
    apertura = " " + " ".join(w[:CAPO]) + " "
    da = flat.find(apertura)
    while da >= 0:
        i = flat.count(" ", 0, da)   # the word the opening starts at
        finestra = Counter(parole_pdf[i:i + 2 * len(w) + 60])
        manca = Counter(w) - finestra
        if sum(manca.values()) <= len(w) // 10 and not any(x in manca for x in w[-CAPO:] if len(x) >= 4):
            return True
        da = flat.find(apertura, da + 1)
    return False


def confronta(piano, flat):
    """{'stampati': n, 'tagliati': [...], 'assenti': [...]}: each text's first and last CAPO words
    in sequence, or (a table read in another order) all its words just after its opening.
    One end printing and not the other is a cut only if the text prints from its start for at least
    half its words and stops at least CAPO words before its end (a cut by the server's limit loses
    a text's tail, not a word or two; the run's read-back has already compared every saved text): the school reuses openings («L'istituto comprensivo … è …»),
    so a text that isn't printed can share its first words with one that is."""
    parole_pdf = flat.split()
    out = {"stampati": 0, "tagliati": [], "assenti": []}
    for pagina, campo, w in testi_del_piano(piano):
        e, lo = esito(w, flat, parole_pdf)
        if e == "intero":
            out["stampati"] += 1
        elif e == "tagliato":
            out["tagliati"].append((pagina, campo, " ".join(w[:8]), " ".join(w[lo:lo + 8]), lo, len(w)))
        else:
            out["assenti"].append((pagina, campo, " ".join(w[:8])))
    return out


def esito(w, flat, parole_pdf=None):
    """(«intero» | «tagliato» | «assente», how many of its first words print in sequence): one text's
    words `w` in a PDF's cleaned words `flat` (confronta's rule, for the preview and attuale.py)."""
    c = lambda x: (" " + " ".join(x) + " ") in flat
    if (c(w[:CAPO]) and c(w[-CAPO:])) or _intero_in_disordine(w, flat, parole_pdf if parole_pdf is not None else flat.split()):
        return "intero", len(w)
    lo, hi = 0, len(w)   # the longest prefix that prints (presence shrinks as the prefix grows)
    while lo < hi:
        m = (lo + hi + 1) // 2
        lo, hi = (m, hi) if c(w[:m]) else (lo, m - 1)
    if lo >= max(CAPO, len(w) / 2) and len(w) - lo < CAPO:
        return "intero", lo   # all but its last few words, which a table's layout can put elsewhere
    if lo >= max(CAPO, len(w) / 2):
        return "tagliato", lo
    return "assente", lo


def trova_anteprima(dopo=None, wait=90):
    """The finished .pdf or .zip in ~/Downloads newer than `dopo` (epoch) or the last 15 minutes."""
    cutoff = dopo or time.time() - 15 * 60
    deadline = time.time() + wait
    while True:
        try:
            files = list(DOWNLOADS.iterdir())
        except OSError as err:
            print(f"no file: ~/Downloads is not readable here ({err}): pass --file")
            sys.exit(2)
        busy = [p for p in files if p.suffix in (".crdownload", ".download", ".part")]
        nuovi = sorted((p for p in files if p.suffix.lower() in (".pdf", ".zip") and p.stat().st_mtime >= cutoff - 2),
                       key=lambda p: p.stat().st_mtime, reverse=True)
        if nuovi and not busy:
            size = nuovi[0].stat().st_size
            time.sleep(1.5)
            if nuovi[0].exists() and nuovi[0].stat().st_size == size:
                return nuovi[0]
        if time.time() > deadline:
            return None
        time.sleep(2)


def pdf_da(file, tmp):
    """The PTOF's PDF: the file itself, or a zip's largest PDF (the plan; the others are allegati)."""
    if file.suffix.lower() != ".zip":
        return file
    with zipfile.ZipFile(file) as z:
        pdfs = [i for i in z.infolist() if i.filename.lower().endswith(".pdf")]
        if not pdfs:
            print(f"no file: {file.name} holds no PDF")
            sys.exit(2)
        top = max(pdfs, key=lambda i: i.file_size)
        return Path(z.extract(top, tmp))


def anteprima(argv):
    piano = json.loads(Path(argv[0]).read_text())
    opt = lambda k: argv[argv.index(k) + 1] if k in argv else None
    dopo = opt("--dopo")
    if dopo:
        from datetime import datetime
        dopo = datetime.fromisoformat(dopo.replace("Z", "+00:00")).timestamp()
    src = Path(opt("--file")).expanduser() if opt("--file") else trova_anteprima(dopo)
    if not src or not src.exists():
        print("no file: no finished .pdf or .zip in ~/Downloads since the preview was downloaded")
        sys.exit(2)
    with tempfile.TemporaryDirectory() as tmp:
        pdf = pdf_da(src, tmp)
        dest = Path(opt("--out") or ".") / f"anteprima-ptof-{date.today().isoformat()}.pdf"
        if pdf.resolve() != dest.resolve():
            shutil.copyfile(pdf, dest)
        raw, flat, n, tool = testo_anteprima(dest)
    if raw is None:   # neither pdftotext nor macOS's PDFKit: the user reads it, unchecked
        print(f"file: {dest.resolve()} (downloaded as {src.name})")
        print("no check: no tool here reads a PDF's text (pdftotext, or macOS's PDFKit)")
        sys.exit(3)
    aree = aree_mancanti(raw)
    r = confronta(piano, flat)
    totale = r["stampati"] + len(r["tagliati"]) + len(r["assenti"])
    print(f"file: {dest.resolve()} ({n} pages; downloaded as {src.name}; read with {tool})")
    print(f"areas: {len(AREE_ANTEPRIMA) - len(aree)} of {len(AREE_ANTEPRIMA)}" + (f"; missing: {', '.join(aree)}" if aree else ""))
    print(f"texts: {r['stampati']} of {totale} print whole; {len(r['tagliati'])} cut; {len(r['assenti'])} not printed")
    for pagina, campo, a, b, n, tot in r["tagliati"]:
        print(f"cut      {pagina} «{campo}»: «{a} …» prints {n} of {tot} words, up to «… {b}»")
    for pagina, campo, a in r["assenti"]:
        print(f"absent   {pagina} «{campo}»: «{a} …»")
    ferma = [f"area missing: {', '.join(aree)}"] if aree else []
    if r["tagliati"]:
        ferma.append(f"{len(r['tagliati'])} text(s) cut")
    print("stop: " + "; ".join(ferma) if ferma else "ok")
    sys.exit(1 if ferma else 0)


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "save":
        save()
    elif len(sys.argv) == 4 and sys.argv[1] == "save" and sys.argv[2] == "--as":
        save(name=re.sub(r"[^a-z0-9.]+", "-", sys.argv[3].lower()).strip("-"))
    elif len(sys.argv) == 3 and sys.argv[1] == "check":
        check(sys.argv[2])
    elif len(sys.argv) == 2 and sys.argv[1] == "table":
        table()
    elif len(sys.argv) >= 3 and sys.argv[1] == "anteprima":
        anteprima(sys.argv[2:])
    else:
        sys.exit(__doc__)
