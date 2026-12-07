#!/usr/bin/env python3
"""A school's RAV as data: its priorità-traguardo pairs and its obiettivi di processo, read from the
public Scuola in Chiaro page («Naviga il RAV», no SIDI login) and from «Priorità desunte dal RAV» on
the PTOF (the pairs' numbers there): `rav_sintesi.py leggi` writes it. The school's folder holds it as
`rav.json`; the guides cite it, the recipes tick its pairs by number (`coppia`), and coerenza.py holds
the plan to it.

    {"formato": 1, "anno": "2026/27", "fonte": "the page it was read from", "letto": "2026-12-05",
     "coppie": [{"n": 32, "area": "Risultati scolastici", "priorita": "…", "traguardo": "…"}, …],
     "obiettivi": [{"sigla": "R1", "area": "Curricolo, progettazione e valutazione", "testo": "…",
                    "coppie": [36, 32, 39]}, …]}

`n` is the pair's number on the portal (the box's hidden numPrtTrg, «Priorità desunte dal RAV»);
`sigla` numbers the obiettivi for the guides (R1, R2, …); an obiettivo's `coppie` are the pairs the RAV
links it to. Texts as the page shows them.

    python3 portale/rav.py [FILE]     check the school's rav.json (or FILE) and print it in brief
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scuola  # noqa: E402

FORMATO = 1
FILE = scuola.RADICE / "rav.json"
# the RAV's areas (the portal's names): esiti for the pairs, processi for the obiettivi
AREE_ESITI = ("Risultati di sviluppo e apprendimento nella scuola dell'infanzia", "Risultati scolastici",
              "Risultati nelle prove standardizzate nazionali", "Competenze chiave europee", "Risultati a distanza",
              "Esiti in termini di benessere a scuola")
AREE_PROCESSI = ("Curricolo, progettazione e valutazione", "Ambiente di apprendimento", "Inclusione e differenziazione",
                 "Continuità e orientamento", "Orientamento strategico e organizzazione della scuola",
                 "Sviluppo e valorizzazione delle risorse umane",
                 "Integrazione con il territorio e rapporti con le famiglie")


def _piega(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _testo(x):
    """x when it is a non-empty text, else "" (a wrong type is reported, never raised)."""
    return x.strip() if isinstance(x, str) else ""


def errori(doc):
    """Everything wrong with a rav.json document, as lines (empty = clean). Never raises: the engine
    reads the file on import and the gates report it."""
    out = []
    if isinstance(doc, dict) and doc.get("errore"):
        return [f"rav.json: {doc['errore']}"]
    if not isinstance(doc, dict) or doc.get("formato") != FORMATO:
        return [f"rav.json: not of format {FORMATO}"]
    if not isinstance(doc.get("coppie"), list) or not isinstance(doc.get("obiettivi", []), list):
        return ["rav.json: «coppie» and «obiettivi» are lists"]
    for k in ("anno", "fonte"):
        if not _testo(doc.get(k)):
            out.append(f"rav.json: «{k}» is missing (the school year, the page it was read from)")
    coppie, numeri = doc["coppie"], set()
    if not coppie:
        out.append("rav.json: no coppie")
    esiti = {_piega(a) for a in AREE_ESITI}
    for i, c in enumerate(coppie, 1):
        w = f"rav.json coppia #{i}"
        if not isinstance(c, dict):
            out.append(f"{w}: not an object")
            continue
        if not _numero(c.get("n")):
            out.append(f"{w}: «n» is the pair's number on the portal")
        elif c["n"] in numeri:
            out.append(f"{w}: number {c['n']} twice")
        else:
            numeri.add(c["n"])
        if _piega(_testo(c.get("area"))) not in esiti:
            out.append(f"{w}: area «{c.get('area')}» is not one of the RAV's esiti")
        for k in ("priorita", "traguardo"):
            if not _testo(c.get(k)):
                out.append(f"{w}: «{k}» is empty (a text)")
    processi = {_piega(a) for a in AREE_PROCESSI}
    sigle = set()
    for i, o in enumerate(doc.get("obiettivi", []), 1):
        w = f"rav.json obiettivo #{i}"
        if not isinstance(o, dict):
            out.append(f"{w}: not an object")
            continue
        sigla = _testo(o.get("sigla"))
        if not re.fullmatch(r"R\d+", sigla) or sigla in sigle:
            out.append(f"{w}: «sigla» is R1, R2, … once each")
        sigle.add(sigla)
        if _piega(_testo(o.get("area"))) not in processi:
            out.append(f"{w}: area «{o.get('area')}» is not one of the RAV's processi")
        if not _testo(o.get("testo")):
            out.append(f"{w}: «testo» is empty (a text)")
        cp = o.get("coppie")
        if not isinstance(cp, list) or not cp:
            out.append(f"{w}: «coppie» is a list of the pairs it serves (at least one)")
            continue
        for n in cp:
            if not _numero(n) or n not in numeri:
                out.append(f"{w}: pair {n!r} is not one of the coppie")
    return out


def _numero(n):
    return isinstance(n, int) and not isinstance(n, bool) and n >= 1


def carica(path=None):
    """The school's rav.json, or None when it has none; a file that is not JSON comes back as
    {"errore": why}, which errori() reports (the engine imports this: it must not stop on a bad file)."""
    p = Path(path) if path else FILE
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text())
    except (ValueError, UnicodeDecodeError) as e:
        return {"errore": f"not JSON ({e})"}


def valido(doc):
    """The document when it is clean, else None: what the other tools read (rav.py reports the rest)."""
    return doc if doc is not None and not errori(doc) else None


def coppie(doc):
    """{n: pair} of the well-formed pairs (errori() reports the others)."""
    c = (doc or {}).get("coppie") if isinstance(doc, dict) else None
    return {x["n"]: x for x in c if isinstance(x, dict) and _numero(x.get("n"))} if isinstance(c, list) else {}


def main(argv):
    path = argv[0] if argv else None
    doc = carica(path)
    if doc is None:
        sys.exit(f"manca: {path or FILE}")
    err = errori(doc)
    for line in err:
        print(line)
    d = doc if isinstance(doc, dict) else {}
    n = lambda k: len(d[k]) if isinstance(d.get(k), list) else 0  # noqa: E731
    print(f"RAV {d.get('anno')}: {n('coppie')} coppie, {n('obiettivi')} obiettivi di processo; {len(err)} problem(s)")
    sys.exit(1 if err else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
