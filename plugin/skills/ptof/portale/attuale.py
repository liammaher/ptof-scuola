#!/usr/bin/env python3
"""The school's current PTOF as data: what it has on each page now, and where that was read.

Two sources, each value saying which:
- **the crawl** (primary): a record's `valori` (crawl.js, since plugin 0.6.5) hold what each box holds
  as the page shows it: texts, a menu's choice, each tick with its row and RAV pair, each checklist
  voce's tick, stato and text, a list's rows. Exact, per box, but only for the records the crawl
  read (a list's first record or two);
- **the PDF**: the PTOF as the portal prints it (Genera PDF's four area files, the «Scarica
  Anteprima» file, or the published PTOF from Scuola in Chiaro). Split by each page's header into the
  portal's sections, each mapped to its menu page by title; every record of every list prints there.
  It also says, for each crawl text, whether it prints whole, cut or not at all (pdf_check's rule), and
  it gives the links the portal prints: each RAV pair's «ATTIVITA' DI AMPLIAMENTO COLLEGATE» and each
  PdM percorso's pairs and obiettivi di processo (matched to rav.json by their texts).

The school's folder holds the result as `attuale.json`:

    {"formato": 1, "letto": "2026-12-07",
     "fonti": {"crawl": {"tipo": "crawl", "file": "…", "pagine": 60},
               "pdf1": {"tipo": "pdf", "file": "materiale/pdf-portale/…pdf", "sha256": "…", "pagine": 131,
                        "strumento": "pdftotext"}},
     "pagine": {"curricolo/19": {"fonte": "crawl", "letto": "<when crawled>",
         "campi": [{"campo": "summernoteSottosezione", "l": "…", "valore": "…",
                    "stampa": {"fonte": "pdf1", "pagina": 128, "esito": "intero"}}],
         "spunte": [{"campo": "…", "l": "…", "riga": "…", "coppia": 32}],
         "voci": [{"voce": "BEN|001|1|1", "l": "…", "spunta": true, "stato": "…", "valore": "…", "attivita": ["…"]}],
         "righe": [["cella", "…"]]}},
     "sezioni": [{"fonte": "pdf1", "area": "L'offerta formativa", "titolo": "…", "chiave": "curricolo/19",
                  "da": 128, "a": 130, "testo": "…"}],
     "collegamenti": {
         "coppie": [{"n": 32, "area": "…", "attivita": ["…"], "fonte": "pdf2", "pagina": 2}],
         "percorsi": [{"titolo": "…", "coppie": [32], "obiettivi": ["R3"], "fonte": "pdf2", "pagina": 9}],
         "crawl": [{"chiave": "scelte-strategiche/04/percorso", "titolo": "…", "coppie": [32], "obiettivi": ["…"]}]},
     "senza_valori": ["…"]}

`campo` names a box as the dictionary does (its name, else `id:…`, else `l:…`); `valore` is the box's
value as words (testo_di: an editor's HTML read as text, a block a line, images and styles out); a menu's
choice or a number keeps its `tipo`. A section's `chiave` is null when no menu page has its
title. A pair's `n` is null when rav.json has no pair with its texts (an older RAV on the portal).

    python3 portale/attuale.py leggi [--crawl EXPORT] [--pdf F] [--pdf F …] [--rav F] [--out F [--sovrascrivi]]
    python3 portale/attuale.py [FILE]     check the school's attuale.json (or FILE) and print it in brief

`leggi` with no --crawl reads the school's catalogue (the records with `valori`); with no --pdf, the
newest PDF of each area in the school's materiale/pdf-portale/ (pdf_check's names). Without --out it
prints a summary. Nothing here opens SIDI; the PDF is read from disk.
"""
import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import scuola  # noqa: E402
import rav as R  # noqa: E402

FORMATO = 1
FILE = scuola.RADICE / "attuale.json"
PDF_DIR = scuola.RADICE / "materiale" / "pdf-portale"
TESTI = ("text", "textarea", "richtext", "email", "url")   # the kinds whose value is words
ESITI_STAMPA = ("intero", "tagliato", "assente", "corto")
# the sections whose prints carry links (their menu page)
PRIORITA, PDM = "scelte-strategiche/02", "scelte-strategiche/04"
ATTIVITA_COLLEGATE = "attivita di ampliamento collegate"
OBIETTIVO_N = "listaAree[].obiettiviRav[].flgChecked"   # a percorso's obiettivo box (coerenza.py)
TITOLO = re.compile(r"(^|[^a-z])titolo", re.I)
# blank forms the crawl reads (catalogo.MODELLI: a new scheda, the percorsi the guides leave): their
# defaults are not the school's, nor are their copies under each voce (curricolo/scheda-attivita#BEN …)
MODELLI = ("curricolo/scheda-attivita", "scelte-strategiche/05/area-05/percorso",
           "scelte-strategiche/05/area-05/percorso-extracurricolare", "curricolo/18/percorso")


def piega(s):
    """For comparing, never for writing: any mark between words a space (’ ' . ,), accents off, lower case."""
    return R._piega(re.sub(r"[^\w]+", " ", s or ""))


# ---- the crawl -------------------------------------------------------------------------------------

def nome_campo(f):
    """A box as the dictionary names it: its name, else id:…, else l:… (bozza.scheletro's order)."""
    if f.get("n"):
        return f["n"]
    if f.get("id"):
        return "id:" + f["id"]
    return "l:" + (f.get("l") or "")


def da_crawl(rec):
    """One crawl record's values as an attuale page, or None when it has none (crawled before 0.6.5)."""
    val = rec.get("valori")
    if not isinstance(val, dict):
        return None
    campi_rec = rec.get("campi") or []
    campi, spunte = [], []
    for x in val.get("campi") or []:
        i = x.get("c")
        if not isinstance(i, int) or not 0 <= i < len(campi_rec):
            continue
        f = campi_rec[i]
        if f.get("dis") and not (f.get("n") or f.get("id") or f.get("l")):
            continue   # the portal's own text (a RAV pair's priorità and traguardo): locked, nameless, not the school's
        base = {"campo": nome_campo(f), "l": f.get("l") or ""}
        if x.get("on"):
            s = {**base, **({"riga": x["r"]} if x.get("r") else {}), **({"coppia": x["cp"]} if x.get("cp") else {})}
            spunte.append(s)
        elif isinstance(x.get("v"), str):
            testo = f.get("k") in TESTI
            v = testo_di(x["v"]) if testo else x["v"]
            if v:
                campi.append({**base, "valore": v, **({} if testo else {"tipo": f.get("k") or ""})})
    voci = []
    for v in val.get("voci") or []:
        if not isinstance(v, dict) or not v.get("k"):
            continue
        lab = next((y.get("l") for y in rec.get("voci") or [] if y.get("k") == v["k"]), "")
        o = {"voce": v["k"], "l": lab or "", "spunta": bool(v.get("on"))}
        for a, b in (("stato", "stato"), ("testo", "valore"), ("specificare", "specificare"), ("att", "attivita")):
            if v.get(a):
                o[b] = testo_di(v[a]) if a == "testo" else v[a]
        if not o.get("valore"):
            o.pop("valore", None)
        voci.append(o)
    out = {"fonte": "crawl", "letto": rec.get("crawled") or ""}
    for k, x in (("campi", campi), ("spunte", spunte), ("voci", voci)):
        if x:
            out[k] = x
    if val.get("righe"):
        out["righe"] = [r for t in val["righe"] for r in t]
    return out


def titolo_record(pg):
    """The title a record carries (its first box labelled «Titolo…»), for the links read from the crawl."""
    for c in pg.get("campi", []):
        if TITOLO.search(c.get("l") or "") or TITOLO.search(c["campo"]):
            return piega(c["valore"]) and " ".join(c["valore"].split())
    return ""


# ---- the PDF ---------------------------------------------------------------------------------------

def _aree():
    import pdf_check
    return {piega(a): a for a in pdf_check.AREE_ANTEPRIMA}


def menu():
    """{path: title} of the portal's side menu: the school's catalogue's (menu.json), else the engine's."""
    import scopri
    p = scuola.CATALOGO / "menu.json"
    m = json.loads(p.read_text()) if p.is_file() else scopri.menu_struttura()
    return {k: v.get("t", "") for k, v in m.items() if isinstance(v, dict)}


# each printed area's menu pages: two pages can share a title («Aspetti generali»), the area tells them apart
AREE_MENU = {"La scuola e il suo contesto": "scuola-contesto/", "Le scelte strategiche": "scelte-strategiche/",
             "L'offerta formativa": "curricolo/", "Organizzazione": "modello-organizzativo/"}


def chiave_di(titolo, titoli, area=""):
    """The menu page whose title is the section's (folded, whole), within its area when two share it; None."""
    f = piega(titolo)
    hit = [k for k, t in titoli.items() if piega(t) == f]
    if len(hit) > 1 and AREE_MENU.get(area):
        hit = [k for k in hit if k.startswith(AREE_MENU[area])]
    return hit[0] if len(hit) == 1 else None


def _titolo(righe):
    import html
    return " ".join(html.unescape(" ".join(righe).replace("<br>", " ")).split())


def sezioni_pdf(pdf, fonte, titoli):
    """([section], cleaned words with page offsets, tool) of one PDF; None when no tool reads it here."""
    import pdf_check
    raw, tool = pdf_check.estrai(pdf)
    if raw is None:
        return None
    aree = _aree()
    sez, corrente, area = [], None, ""
    pagine = []   # (page number, its words)
    for n, (testata, corpo) in enumerate(pdf_check.pagine_pulite(raw), 1):
        if not testata and not corpo:
            continue
        if testata:
            a = aree.get(piega(testata[0]))
            if a:
                area = a
                titolo = _titolo(testata[1:])
            else:
                titolo = _titolo(testata)
            if piega(titolo) == "indice":
                continue
            if not corrente or (corrente["area"], corrente["titolo"]) != (area, titolo):
                corrente = {"fonte": fonte, "area": area, "titolo": titolo, "chiave": chiave_di(titolo, titoli, area),
                            "da": n, "a": n, "righe": []}
                sez.append(corrente)
        if corrente is None:
            continue
        corrente["a"] = n
        corrente["righe"] += [(n, r) for r in corpo]
        pagine.append((n, pdf_check.parole(" ".join(corpo))))
    for s in sez:
        righe = [(n, r.strip()) for n, r in s.pop("righe") if r.strip()]
        # the section's heading repeats its title on its first page: the body follows it
        s["testo"] = "\n".join(r for _, r in righe)
        s["_pagine"] = [n for n, _ in righe]   # each line's page, for the links' «pagina»; not stored
    return sez, pagine, tool


class Testo:
    """The PDFs' cleaned words as one string, with the page each word is on (for `stampa`)."""

    def __init__(self):
        self.parole, self.dove = [], []

    def aggiungi(self, fonte, pagine):
        for n, w in pagine:
            self.parole += w
            self.dove += [(fonte, n)] * len(w)

    def flat(self):
        if not hasattr(self, "_flat"):
            self._flat = " " + " ".join(self.parole) + " "
        return self._flat

    def parte(self, pagine):
        """The same, only the words on these (fonte, page) pages."""
        t = Testo()
        for p, d in zip(self.parole, self.dove):
            if d in pagine:
                t.parole.append(p)
                t.dove.append(d)
        return t

    def pagina(self, w):
        """(fonte, page) where the text's opening prints, or None."""
        apertura = " " + " ".join(w[:8]) + " "
        i = self.flat().find(apertura)
        if i < 0:
            return None
        return self.dove[self.flat().count(" ", 0, i)]


def testo_della_pagina(chiave, sezioni, testo):
    """The words a record's own section prints (its menu page's: curricolo/06 for curricolo/06/ampliamento#2),
    so a text is judged where it belongs, never by the same words printed elsewhere; all of them when no
    section maps to its page (a scheda attività prints under its voce's page)."""
    menu = [s["chiave"] for s in sezioni if s.get("chiave") and (chiave == s["chiave"] or chiave.startswith(
        (s["chiave"] + "/", s["chiave"] + "#")))]
    if not menu:
        return testo
    c = max(menu, key=len)
    return testo.parte({(s["fonte"], n) for s in sezioni if s.get("chiave") == c for n in range(s["da"], s["a"] + 1)})


def stampa(valore, testo):
    """Whether a crawl text prints in the PDFs: {"esito", "fonte", "pagina"}. A value with fewer than
    three words of letters (an amount, a date, a code) is «corto»: a PDF can't tell it apart."""
    import pdf_check
    w = pdf_check.parole(testo_di(valore))
    if sum(1 for x in w if re.search(r"[a-zà-ÿ]", x)) < pdf_check.PAROLE_MIN:
        return {"esito": "corto"}
    e, _ = pdf_check.esito(w, testo.flat(), testo.parole)
    out = {"esito": e}
    d = testo.pagina(w)
    if d and e != "assente":
        out["fonte"], out["pagina"] = d
    return out


# ---- the links the PDF prints ----------------------------------------------------------------------

def _blocchi(righe, capi):
    """Split lines into [(heading, [lines])] at each line whose folded text is one of `capi`."""
    out, cur = [], None
    for r in righe:
        f = piega(r)
        if f in capi:
            cur = (capi[f], [])
            out.append(cur)
        elif cur is not None:
            cur[1].append(r)
    return out


def _elenco(righe):
    """The items of a bulleted list as pdftotext prints them: a line starting with «•» starts an item
    (the first item has none), a lone «•» is nothing, any other line continues the item before it."""
    out = []
    for r in righe:
        s = r.strip()
        if not s or s == "•":
            continue
        if s.startswith("•") or not out:
            out.append(s.lstrip("• ").strip())
        else:
            out[-1] += " " + s
    return [" ".join(x.split()) for x in out if x]


def _pagine(sez):
    """Each line of the section's text with the PDF page it prints on (its first page when not known)."""
    righe = sez["testo"].splitlines()
    pag = sez.get("_pagine") or []
    return [(pag[i] if i < len(pag) else sez["da"], r) for i, r in enumerate(righe)]


def coppie_stampate(sez, doc_rav):
    """«Priorità desunte dal RAV»: each pair (esito area, Priorità, Traguardo) and the ampliamento
    activities printed under it, numbered from rav.json by both texts; `pagina` is where its Priorità prints."""
    righe = _pagine(sez)
    esiti = {piega(a): a for a in R.AREE_ESITI}
    esiti[piega("Risultati di sviluppo e apprendimento nella scuola dell'infanzia")] = R.AREE_ESITI[0]
    # an esito area's name can wrap over two lines: join a line to the next when together they name one
    unite, i = [], 0
    while i < len(righe):
        due = piega(righe[i][1] + " " + righe[i + 1][1]) if i + 1 < len(righe) else ""
        if due in esiti:
            unite.append((righe[i][0], esiti[due]))
            i += 2
            continue
        unite.append(righe[i])
        i += 1
    out, area, cur, campo = [], "", None, None
    for pag, r in unite:
        f = piega(r)
        if f in esiti:
            area, campo = esiti[f], None
            continue
        if f == "priorita":
            cur = {"area": area, "priorita": "", "traguardo": "", "attivita": [], "_pag": pag}
            out.append(cur)
            campo = "priorita"
            continue
        if cur is None:
            continue
        if f == "traguardo":
            campo = "traguardo"
            continue
        if f == ATTIVITA_COLLEGATE:
            campo = "attivita"
            cur["_att"] = []
            continue
        if campo == "attivita":
            cur["_att"].append(r)
        elif campo:
            cur[campo] = (cur[campo] + " " + r.strip()).strip()
    pairs = R.coppie(doc_rav) if doc_rav else {}
    res = []
    for c in out:
        att = _elenco(c.pop("_att", []))
        pag = c.pop("_pag")
        n = [k for k, p in pairs.items() if piega(p["priorita"]) == piega(c["priorita"])
             and piega(p["traguardo"]) == piega(c["traguardo"])]
        res.append({"n": n[0] if len(n) == 1 else None, "area": c["area"], "priorita": c["priorita"],
                    "traguardo": c["traguardo"], "attivita": att, "fonte": sez["fonte"], "pagina": pag})
    return res


PERCORSO = re.compile(r"^Percorso n°\s*(\d+)\s*:\s*(.*)$")
COLLEGATO = "priorita e traguardo a cui il percorso e collegato"
OBIETTIVI = "obiettivi di processo legati del percorso"
ATTIVITA_PREVISTA = "attivita prevista nel percorso"
TEMPISTICA = "tempistica prevista"


def percorsi_stampati(sez, doc_rav):
    """The PdM's percorsi as printed: title, then «Priorità e traguardo a cui il percorso è collegato»,
    «Obiettivi di processo legati del percorso», «Attività prevista nel percorso: …». The pairs and the
    RAV's obiettivi are found in their blocks by their texts (folded); what else prints there is kept.
    `pagina` is where its title prints."""
    pcs, cur = [], None
    for pag, r in _pagine(sez):
        m = PERCORSO.match(r.strip())
        if m:
            cur = {"numero": int(m.group(1)), "titolo": m.group(2).strip(), "_parti": {"descrizione": []}, "_dove": "descrizione",
                   "_pag": pag, "_segue": "titolo"}
            pcs.append(cur)
            continue
        if cur is None:
            continue
        f = piega(r)
        segue, cur["_segue"] = cur["_segue"], None
        # a title wraps: a percorso's onto a line starting in lower case (its description starts a sentence);
        # an attività's up to «Tempistica prevista per la conclusione dell'attività», two lines at most
        if segue == "titolo" and r.strip()[:1].islower():
            cur["titolo"] += " " + r.strip()
            continue
        if segue in ("attivita", "attivita2") and not f.startswith((TEMPISTICA, COLLEGATO, OBIETTIVI, ATTIVITA_PREVISTA)):
            cur["attivita"][-1] = (cur["attivita"][-1] + " " + r.strip()).strip()
            cur["_segue"] = "attivita2" if segue == "attivita" else None
            continue
        if f.startswith(COLLEGATO):
            cur["_dove"] = "coppie"
        elif f.startswith(OBIETTIVI):
            cur["_dove"] = "obiettivi"
        elif f.startswith(ATTIVITA_PREVISTA):
            cur["_dove"] = "attivita"
            cur.setdefault("attivita", []).append(r.split(":", 1)[1].strip() if ":" in r else "")
            cur["_segue"] = "attivita"
            continue
        else:
            cur["_parti"].setdefault(cur["_dove"], []).append(r)
    pairs = R.coppie(doc_rav) if doc_rav else {}
    obiettivi = (doc_rav or {}).get("obiettivi", []) if isinstance(doc_rav, dict) else []
    out = []
    for p in pcs:
        parti = p.pop("_parti")
        p.pop("_dove")
        p.pop("_segue")
        blocco_c = piega(" ".join(parti.get("coppie", [])))
        blocco_o = piega(" ".join(parti.get("obiettivi", [])))
        p["coppie"] = sorted(n for n, c in pairs.items() if piega(c["priorita"]) and piega(c["priorita"]) in blocco_c)
        p["obiettivi"] = [o["sigla"] for o in obiettivi if isinstance(o, dict) and piega(o.get("testo", ""))
                          and piega(o["testo"]) in blocco_o]
        p["testo_obiettivi"] = " ".join(" ".join(parti.get("obiettivi", [])).split())
        p["fonte"], p["pagina"] = sez["fonte"], p.pop("_pag")
        out.append(p)
    return out


def collegamenti_crawl(pagine):
    """The links a crawled record shows: its ticked RAV pairs (`coppia`) and, on a PdM percorso, its
    ticked obiettivi (their row's words)."""
    out = []
    for k, pg in sorted(pagine.items()):
        cp = sorted({s["coppia"] for s in pg.get("spunte", []) if isinstance(s.get("coppia"), int)})
        ob = [s["riga"] for s in pg.get("spunte", []) if s.get("campo") == OBIETTIVO_N and s.get("riga")]
        if cp or ob:
            out.append({"chiave": k, "titolo": titolo_record(pg), "coppie": cp, "obiettivi": ob})
    return out


# ---- reading ---------------------------------------------------------------------------------------

def pdf_predefiniti():
    """The newest PDF of each area in the school's materiale/pdf-portale/ (pdf_check's names)."""
    import pdf_check
    out = []
    for slug in pdf_check.ORDER:
        f = sorted(PDF_DIR.glob(f"*-{slug}.pdf"))
        if f:
            out.append(f[-1])
    return out


def _rel(p):
    p = Path(p).resolve()
    try:
        return str(p.relative_to(scuola.RADICE.resolve()))
    except ValueError:
        return p.name


def leggi(recs, pdfs, doc_rav=None, crawl_nome="catalogo"):
    """The attuale document from crawl records (with `valori`) and PDF files."""
    doc = {"formato": FORMATO, "letto": date.today().isoformat(), "fonti": {}, "pagine": {}, "sezioni": [],
           "collegamenti": {"coppie": [], "percorsi": [], "crawl": []}}
    senza = []
    for rec in recs:
        k = rec.get("key") or ""
        if not k or k.endswith("#nuovo") or k.split("#")[0] in MODELLI:   # a blank form holds nothing of the school's
            continue
        if rec.get("origine") == "struttura":   # the portal's generic form (scopri.py nuova), never crawled here
            continue
        pg = da_crawl(rec)
        if pg is None:
            senza.append(k)
        elif any(pg.get(x) for x in ("campi", "spunte", "voci", "righe")):
            doc["pagine"][k] = pg
    if doc["pagine"]:
        doc["fonti"]["crawl"] = {"tipo": "crawl", "file": crawl_nome, "pagine": len(doc["pagine"])}
    if senza:
        doc["senza_valori"] = sorted(senza)
    titoli = menu()
    testo = Testo()
    for i, f in enumerate(pdfs, 1):
        fonte = f"pdf{i}"
        letto = sezioni_pdf(f, fonte, titoli)
        if letto is None:
            doc.setdefault("non_letti", []).append(_rel(f))
            continue
        sez, pagine, tool = letto
        doc["fonti"][fonte] = {"tipo": "pdf", "file": _rel(f), "sha256": hashlib.sha256(Path(f).read_bytes()).hexdigest(),
                               "pagine": max((s["a"] for s in sez), default=0), "strumento": tool}
        doc["sezioni"] += sez
        testo.aggiungi(fonte, pagine)
    if testo.parole:
        for k, pg in doc["pagine"].items():
            t = testo_della_pagina(k, doc["sezioni"], testo)
            for c in pg.get("campi", []):
                if "tipo" not in c:
                    c["stampa"] = stampa(c["valore"], t)
            for v in pg.get("voci", []):
                if v.get("valore"):
                    v["stampa"] = stampa(v["valore"], t)
    for s in doc["sezioni"]:
        if s["chiave"] == PRIORITA:
            doc["collegamenti"]["coppie"] += coppie_stampate(s, doc_rav)
        elif s["chiave"] == PDM:
            doc["collegamenti"]["percorsi"] += percorsi_stampati(s, doc_rav)
    for s in doc["sezioni"]:
        s.pop("_pagine", None)
    doc["collegamenti"]["crawl"] = collegamenti_crawl(doc["pagine"])
    return doc


# ---- checking --------------------------------------------------------------------------------------

def _t(x):
    return isinstance(x, str)


def _in(x, coll):
    """x is a text and one of coll (a list or a dict would raise in a set)."""
    return _t(x) and x in coll


def _lista(d, k, out, w):
    """d[k] when it is a list (missing: empty); else (null, a text, …) a line in `out` and an empty list."""
    if k not in d or isinstance(d[k], list):
        return d.get(k, [])
    out.append(f"{w} is a list")
    return []


def errori(doc):
    """Everything wrong with an attuale.json document, as lines (empty = clean). Never raises."""
    if isinstance(doc, dict) and doc.get("errore"):
        return [f"attuale.json: {doc['errore']}"]
    if not isinstance(doc, dict) or doc.get("formato") != FORMATO:
        return [f"attuale.json: not of format {FORMATO}"]
    out = []
    if not _t(doc.get("letto")) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", doc["letto"]):
        out.append("attuale.json: «letto» is the date it was read (AAAA-MM-GG)")
    fonti = doc.get("fonti")
    if not isinstance(fonti, dict) or not fonti:
        return out + ["attuale.json: «fonti» names where it was read (the crawl, a PDF)"]
    for nome, f in fonti.items():
        if not isinstance(f, dict) or f.get("tipo") not in ("crawl", "pdf") or not _t(f.get("file")):
            out.append(f"attuale.json fonte «{nome}»: «tipo» crawl or pdf, and its «file»")
        elif f["tipo"] == "pdf" and not (_t(f.get("sha256")) and re.fullmatch(r"[0-9a-f]{64}", f["sha256"])):
            out.append(f"attuale.json fonte «{nome}»: a PDF carries its «sha256»")
    pdf = {n for n, f in fonti.items() if isinstance(f, dict) and f.get("tipo") == "pdf"}
    for k in ("senza_valori", "non_letti"):
        if k in doc and not (isinstance(doc[k], list) and all(map(_t, doc[k]))):
            out.append(f"attuale.json: «{k}» is a list of texts")
    pagine = doc.get("pagine", {})
    if not isinstance(pagine, dict):
        return out + ["attuale.json: «pagine» is an object of page keys"]
    if pagine and "crawl" not in fonti:
        out.append("attuale.json: pages read from a crawl, but «fonti» names none")

    def stampa_ok(s, w):
        if s is None:
            return
        if not isinstance(s, dict) or s.get("esito") not in ESITI_STAMPA:
            out.append(f"{w}: «stampa» has an «esito» ({', '.join(ESITI_STAMPA)})")
        elif "fonte" in s and (not _in(s["fonte"], pdf) or not isinstance(s.get("pagina"), int)):
            out.append(f"{w}: «stampa» names a PDF of «fonti» and its page")

    for k, pg in pagine.items():
        w = f"attuale.json «{k}»"
        if not isinstance(pg, dict) or pg.get("fonte") != "crawl":
            out.append(f"{w}: a page read from the crawl («fonte»: «crawl»)")
            continue
        for i, c in enumerate(_lista(pg, "campi", out, f"{w}: «campi»"), 1):
            if not isinstance(c, dict) or not _t(c.get("campo")) or not c["campo"] or not _t(c.get("valore")):
                out.append(f"{w} campo #{i}: «campo» and «valore» are texts")
                continue
            stampa_ok(c.get("stampa"), f"{w} «{c['campo']}»")
        for i, s in enumerate(_lista(pg, "spunte", out, f"{w}: «spunte»"), 1):
            if not isinstance(s, dict) or not _t(s.get("campo")) or ("coppia" in s and not R._numero(s["coppia"])):
                out.append(f"{w} spunta #{i}: «campo» a text, «coppia» a pair's number")
        for i, v in enumerate(_lista(pg, "voci", out, f"{w}: «voci»"), 1):
            if not isinstance(v, dict) or not _t(v.get("voce")) or "|" not in v["voce"] or not isinstance(v.get("spunta"), bool):
                out.append(f"{w} voce #{i}: «voce» a key (GRP|…), «spunta» true or false")
                continue
            if "valore" in v and not _t(v["valore"]):
                out.append(f"{w} voce {v['voce']}: «valore» is a text")
            stampa_ok(v.get("stampa"), f"{w} voce {v['voce']}")
        if "righe" in pg and not (isinstance(pg["righe"], list) and all(isinstance(r, list) and all(map(_t, r)) for r in pg["righe"])):
            out.append(f"{w}: «righe» is a list of rows of texts")
    sez = doc.get("sezioni", [])
    if not isinstance(sez, list):
        return out + ["attuale.json: «sezioni» is a list"]
    for i, s in enumerate(sez, 1):
        w = f"attuale.json sezione #{i}"
        if not isinstance(s, dict) or not _in(s.get("fonte"), pdf) or not _t(s.get("titolo")) or not _t(s.get("testo")):
            out.append(f"{w}: «fonte» a PDF of «fonti», «titolo» and «testo» texts")
            continue
        if not (isinstance(s.get("da"), int) and isinstance(s.get("a"), int) and 1 <= s["da"] <= s["a"]):
            out.append(f"{w}: «da» and «a» are its first and last page")
        if s.get("chiave") is not None and not _t(s["chiave"]):
            out.append(f"{w}: «chiave» is a menu page or null")
    col = doc.get("collegamenti", {})
    if not isinstance(col, dict):
        return out + ["attuale.json: «collegamenti» is an object"]
    testi = lambda x: isinstance(x, list) and all(map(_t, x))                  # noqa: E731
    numeri = lambda x: isinstance(x, list) and all(R._numero(n) for n in x)   # noqa: E731
    for i, c in enumerate(_lista(col, "coppie", out, "attuale.json: «collegamenti» «coppie»"), 1):
        if not isinstance(c, dict) or not (c.get("n") is None or R._numero(c["n"])) or not testi(c.get("attivita")):
            out.append(f"attuale.json collegamento coppia #{i}: «n» a pair's number or null, «attivita» a list of titles")
        elif not _in(c.get("fonte"), pdf):
            out.append(f"attuale.json collegamento coppia #{i}: «fonte» a PDF of «fonti»")
    for i, p in enumerate(_lista(col, "percorsi", out, "attuale.json: «collegamenti» «percorsi»"), 1):
        if (not isinstance(p, dict) or not _t(p.get("titolo")) or not numeri(p.get("coppie")) or not testi(p.get("obiettivi"))
                or ("attivita" in p and not testi(p["attivita"]))):
            out.append(f"attuale.json percorso #{i}: «titolo», «coppie» (numbers), «obiettivi» (sigle), «attivita» (titles)")
        elif not _in(p.get("fonte"), pdf):
            out.append(f"attuale.json percorso #{i}: «fonte» a PDF of «fonti»")
    for i, c in enumerate(_lista(col, "crawl", out, "attuale.json: «collegamenti» «crawl»"), 1):
        if (not isinstance(c, dict) or not _in(c.get("chiave"), pagine) or not _t(c.get("titolo"))
                or not numeri(c.get("coppie")) or not testi(c.get("obiettivi"))):
            out.append(f"attuale.json collegamento crawl #{i}: «chiave» a page of «pagine», «titolo», «coppie» (numbers), "
                       "«obiettivi» (texts)")
    return out


def carica(path=None):
    """The school's attuale.json, None when it has none, {"errore": why} when it is not JSON."""
    p = Path(path) if path else FILE
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text())
    except (ValueError, UnicodeDecodeError) as e:
        return {"errore": f"not JSON ({e})"}


def valido(doc):
    return doc if doc is not None and not errori(doc) else None


# ---- reading it ------------------------------------------------------------------------------------

BLOCCHI = r"br|p|div|li|ul|ol|tr|td|th|table|tbody|thead|h[1-6]|blockquote|pre"


def testo_di(valore):
    """A value as words a person reads: a block's tags a line break, an inline tag nothing (an editor
    may wrap each letter in its own <span>), entities read, spaces made one."""
    import html
    s = re.sub(rf"</?({BLOCCHI})\b[^>]*>", "\n", valore or "", flags=re.I)
    s = html.unescape(re.sub(r"<[^>]+>", "", s))
    return "\n".join(" ".join(r.split()) for r in s.splitlines() if r.strip())


def testi_di(doc, chiave, campo=None):
    """The texts the school has on a page today (crawl values, and the PDF sections mapped to it), or
    one box's (`campo`: a box's name or `voce:KEY`): [(text, where)]. A list's page is all its records
    read (`KEY`, `KEY#2`, …): a guide names the page, never the order the crawl met them in."""
    out = []
    if not isinstance(doc, dict):
        return out
    for k, pg in sorted((doc.get("pagine") or {}).items()):
        if k != chiave and not k.startswith(chiave + "#"):
            continue
        for c in pg.get("campi", []):
            if campo in (None, c["campo"]):
                out.append((c["valore"], f"crawl {k} «{c['campo']}»"))
        for v in pg.get("voci", []):
            if v.get("valore") and campo in (None, "voce:" + v["voce"]):
                out.append((v["valore"], f"crawl {k} voce {v['voce']}"))
    if campo is None:
        fonti = doc.get("fonti") or {}
        for s in doc.get("sezioni") or []:
            if s.get("chiave") == chiave:
                f = (fonti.get(s["fonte"]) or {}).get("file", s["fonte"])
                out.append((s["testo"], f"{f} pp. {s['da']}-{s['a']} «{s['titolo']}»"))
    return out


def citato(quote, doc, chiave, campo=None):
    """Where the school's words `quote` are, word for word (folded), on that page or box today; None."""
    q = piega(testo_di(quote))
    if len(q.split()) < 3:
        return None
    for testo, dove in testi_di(doc, chiave, campo):
        if f" {q} " in f" {piega(testo_di(testo))} ":   # whole words: «ente» is not in «dipendente»
            return dove
    return None


# A guide quotes what the school has today with a marker after the words: «> …<!--oggi:KEY-->» (any
# text the school has on that page, any record of a list: a box, a voce, its PDF section) or
# «<!--oggi:KEY#BOX-->» (one box: its name, or voce:GRP|…). The quote is the paragraph's text before the marker, blockquote signs, quotation
# marks and other markers out; it must be in attuale.json word for word (folded), three words at least.
OGGI = re.compile(r"<!--oggi:([^#>\s]+)(?:#([^>]+?))?-->")


def citazioni(testo):
    """[(line number, key, box or None, quoted words)] of a guide's «oggi» markers."""
    out, para, inizio = [], [], 1
    righe = testo.splitlines() + [""]
    for i, r in enumerate(righe, 1):
        if r.strip():
            if not para:
                inizio = i
            para.append(r)
            continue
        if para:
            blocco = "\n".join(re.sub(r"^\s*>\s?", "", x) for x in para)
            pos = 0
            for m in OGGI.finditer(blocco):
                q = re.sub(r"<!--.*?-->", "", blocco[pos:m.start()], flags=re.S)
                q = re.sub(r"[«»“”`*_]", " ", q)
                out.append((inizio + blocco[:m.start()].count("\n"), m.group(1), (m.group(2) or "").strip() or None, q))
                pos = m.end()
        para = []
    return out


def errori_guide(doc=None, guide=None):
    """Each «oggi» quote in the school's guides held to attuale.json: lines (empty = clean)."""
    gdir = Path(guide) if guide else scuola.GUIDE
    out = []
    for f in sorted(gdir.glob("*.md")) if gdir.is_dir() else []:
        for riga, chiave, box, q in citazioni(f.read_text()):
            w = f"{f.name}:{riga} «oggi:{chiave}{'#' + box if box else ''}»"
            if doc is None:
                out.append(f"{w}: no attuale.json to hold it to (portale/attuale.py leggi)")
            elif len(piega(testo_di(q)).split()) < 3:
                out.append(f"{w}: quotes fewer than three words")
            elif not testi_di(doc, chiave, box):
                out.append(f"{w}: attuale.json has nothing for that page" + (" and box" if box else ""))
            elif not citato(q, doc, chiave, box):
                out.append(f"{w}: «{' '.join(q.split())[:60]}…» is not what the school has there today")
    return out


def errori_scuola():
    """attuale.json's own problems (when the school has one) and the guides' quotes of it."""
    doc = carica()
    if doc is not None and errori(doc):
        return errori(doc)
    return errori_guide(doc)


def riassunto(doc):
    f = doc.get("fonti", {})
    righe = [f"attuale.json, read {doc.get('letto')}: " + "; ".join(
        f"{n} = {x.get('file')}" + (f" ({x.get('pagine')} pages)" if x.get("tipo") == "pdf" else f" ({x.get('pagine')} records)")
        for n, x in f.items())]
    pg = doc.get("pagine", {})
    tot = {e: 0 for e in ESITI_STAMPA}
    for p in pg.values():
        for c in p.get("campi", []) + p.get("voci", []):
            e = (c.get("stampa") or {}).get("esito")
            if e:
                tot[e] += 1
    righe.append(f"crawl: {len(pg)} pages with values; " + ", ".join(f"{n} {e}" for e, n in tot.items() if n)
                 + (f"; {len(doc['senza_valori'])} crawled before values were read" if doc.get("senza_valori") else ""))
    sez = doc.get("sezioni", [])
    righe.append(f"PDF: {len(sez)} sections, {sum(1 for s in sez if s.get('chiave'))} mapped to a page"
                 + ("; not mapped: " + ", ".join(sorted({s['titolo'] for s in sez if not s.get('chiave')})) if any(not s.get('chiave') for s in sez) else ""))
    col = doc.get("collegamenti", {})
    for c in col.get("coppie", []):
        righe.append(f"  pair {c.get('n') or '?'} ({c.get('area')}): {len(c['attivita'])} activities linked (p. {c.get('pagina')})")
    for p in col.get("percorsi", []):
        righe.append(f"  percorso «{p['titolo']}»: pairs {p['coppie'] or '—'}; RAV obiettivi {p['obiettivi'] or '—'} (p. {p.get('pagina')})")
    for c in col.get("crawl", []):
        righe.append(f"  crawl {c['chiave']} «{c['titolo']}»: pairs {c['coppie'] or '—'}; {len(c['obiettivi'])} obiettivi ticked")
    return "\n".join(righe)


def _arg(argv, k):
    if k not in argv:
        return None
    i = argv.index(k)
    if i + 1 >= len(argv):
        sys.exit(f"{k} wants a value")
    return argv[i + 1]


def main(argv):
    if argv and argv[0] == "leggi":
        argv = argv[1:]
        i = 0
        while i < len(argv):   # every word a known flag or its value: «--pdf a.pdf b.pdf» would drop b.pdf
            if argv[i] in ("--crawl", "--pdf", "--rav", "--out") and i + 1 < len(argv):
                i += 2
            elif argv[i] == "--sovrascrivi":
                i += 1
            else:
                sys.exit(f"leggi: «{argv[i]}» is not --crawl F, --pdf F (once per file), --rav F, --out F or --sovrascrivi")
        crawl = _arg(argv, "--crawl")
        if crawl:
            try:
                data = json.loads(Path(crawl).read_text())
            except (OSError, ValueError) as e:
                sys.exit(f"{crawl}: not a crawl export ({e.__class__.__name__})")
            recs = data.get("pagine") if isinstance(data, dict) else None
            if not isinstance(recs, list):
                sys.exit(f"{crawl}: not a crawl export (no «pagine»)")
            import scuola
            altrui = scuola.altra_scuola(data)
            if altrui:
                sys.exit(f"{crawl}: its pages name {', '.join(altrui[:3])}, never {scuola.codice()}: another school's crawl?")
            nome = Path(crawl).name
        else:
            import catalogo
            recs, nome = list(catalogo.stored().values()), "catalogo"
        pdfs = [Path(argv[i + 1]) for i, a in enumerate(argv) if a == "--pdf" and i + 1 < len(argv)] or pdf_predefiniti()
        for p in pdfs:
            if not p.is_file():
                sys.exit(f"{p}: no such PDF")
        doc_rav = R.valido(R.carica(_arg(argv, "--rav")))
        doc = leggi(recs, pdfs, doc_rav, nome)
        e = errori(doc)
        print(riassunto(doc))
        if doc.get("non_letti"):
            print("not read (no pdftotext nor macOS's PDFKit here): " + ", ".join(doc["non_letti"]))
        if e:
            print("\n".join(e))
            sys.exit(1)
        out = _arg(argv, "--out")
        if out:
            p = Path(out)
            testo = json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
            if p.is_file() and "--sovrascrivi" not in argv:
                vecchio = carica(p)
                if isinstance(vecchio, dict):
                    vecchio = {**vecchio, "letto": doc["letto"]}
                if vecchio == json.loads(testo):
                    print(f"{p}: the same, kept")
                    return
                sys.exit(f"{p} exists and differs: --sovrascrivi to replace it")
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(testo)
            print(f"written: {p}")
        return
    doc = carica(argv[0] if argv else None)
    if doc is None:
        sys.exit(f"manca: {argv[0] if argv else FILE} (portale/attuale.py leggi writes it)")
    e = errori(doc)
    if e:
        sys.exit("\n".join(e))
    print(riassunto(doc))
    print("0 problems")


if __name__ == "__main__":
    main(sys.argv[1:])
