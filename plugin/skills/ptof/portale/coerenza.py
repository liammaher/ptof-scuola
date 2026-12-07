#!/usr/bin/env python3
"""RAV > PTOF > PdM: is the plan coherent with the school's RAV (rav.json)? Not keyword coverage: what
the plan writes on the portal, link by link.

    every RAV pair       is ticked on at least one Piano di Miglioramento percorso, and on at least one
                         activity (an ampliamento initiative, a scheda attività, a PdM attività);
    every obiettivo      of the RAV reaches a PdM percorso: the plan adds it («Aggiungi nuovo obiettivo
                         di processo») or ticks its box there, or the PdM guide says it is linked today
                         (its table row says «c'è già»: the crawl can't see it);
    every pair ticked    is one of the RAV's (a number the RAV doesn't have is a stale link).

What the plan writes counts, and so do the links on the portal today (attuale.json, attuale.py: the
pairs and obiettivi the PDF prints on each PdM percorso, the ampliamento activities it prints under each
pair, the pairs a crawled record ticks), unless the plan unticks that pair or removes that obiettivo on
the same record. A school with no attuale.json counts only the plan (a link already saved is counted
when the plan ticks it again) and the PdM guide's «c'è già» rows. A pair linked today that the RAV
doesn't have is reported as a note, not an incoherence: the plan didn't write it.

The plan is generated for an answer set (default: the made-up answers, the fullest plan); a coherence
that holds only on some answers is reported for those.

    python3 portale/coerenza.py [RISPOSTE.json | --inventate | --non-so]
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rav as R  # noqa: E402
import scuola  # noqa: E402

PERCORSO = "scelte-strategiche/04/percorso"
ATTIVITA = "scelte-strategiche/04/attivita"   # a PdM attività: it serves the pairs its percorso ticks
APRI_PERCORSO = 'COMPILA.apriNuovo("prgpercorso", '
OBIETTIVO_N = "listaAree[].obiettiviRav[].flgChecked"   # an obiettivo of the RAV, its own box on a percorso


def base(k):
    return k.split("#")[0]


def piega(s):
    """Folded for comparing, as attuale.piega: any mark between words a space («L’arte» is «l arte»)."""
    return R._piega(re.sub(r"[^\w]+", " ", s or ""))


def contiene(nome, titolo):
    """A plan's record names a title by words it must contain (piano.Pagina's `record`): «merenda
    intelligente» is «La merenda intelligente». Whole words, folded."""
    n, t = piega(nome), piega(titolo)
    return bool(n) and f" {n} " in f" {t} "


def nome_pagina(pg):
    r = pg.get("ritrova") or {}
    return pg.get("record") or r.get("titolo") or pg.get("titolo") or pg.get("scheda") or pg["chiave"]


def percorso_di(att, percorsi):
    """The percorso page an attività opens under: a new percorso by the title its opener names
    (`COMPILA.apriNuovo("prgpercorso", {…titolo…})`), a saved one whose openers start the attività's."""
    apri = att.get("apri") or []
    for a in apri:
        if isinstance(a, str) and a.startswith(APRI_PERCORSO):   # its ritrova, as JSON (a title may hold «}»)
            titolo = json.JSONDecoder().raw_decode(a[len(APRI_PERCORSO):])[0].get("titolo")
            return next((p for p in percorsi if (p.get("ritrova") or {}).get("titolo") == titolo), None)
    return next((p for p in percorsi if not p.get("nuovo") and p.get("apri")
                 and apri[:len(p["apri"])] == p["apri"] and len(apri) > len(p["apri"])), None)


def stesso(a, b, minimo=20):
    """One obiettivo, though one text may be cut (a table shows the first 60 characters): the folded
    texts agree on the shorter one's length, at least `minimo` letters, and the shorter one looks cut;
    or they are the same words (a short obiettivo, whole)."""
    fa, fb = piega(a), piega(b)
    if fa == fb:
        return bool(fa)
    # a prefix counts only when the shorter text was cut: it ends in «…» or is as long as a cut cell;
    # «Potenziare la didattica laboratoriale» is no cut of «… nelle classi prime e seconde»
    corto = (a if len(fa) <= len(fb) else b).strip()
    tagliato = corto.endswith(("…", "...")) or len(corto) >= TAGLIO
    n = min(len(fa), len(fb))
    return tagliato and n >= minimo and fa[:n] == fb[:n]


TAGLIO = 55   # a table cell shows 60 characters; a text this long may be one


PDM_GUIDA = "piano-di-miglioramento.md"
GIA = "c e gia"   # «c'è già», folded: the PdM guide's word for an obiettivo already linked on the portal


def collegati_ora():
    """The obiettivi the PdM guide says are linked on the portal today: rows of its tables whose last
    cell says «c'è già» (| Area | Obiettivo (testo del RAV) | c'è già: lascialo |). The crawl can't tell:
    a percorso's tables show only each area's first obiettivo."""
    p = scuola.GUIDE / PDM_GUIDA
    if not p.is_file():
        return []
    out = []
    for line in p.read_text().splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.lstrip().startswith("|") else []
        if len(cells) >= 3 and R._piega(cells[-1]).startswith(GIA):
            out += cells[:-1]
    return out


def oggi(att, doc):
    """The links on the portal today, from attuale.json: [{"tipo": "percorsi" | "attivita", "titolo",
    "coppie", "obiettivi": [texts], "dove"}]."""
    if not isinstance(att, dict):
        return []
    testi = {o.get("sigla"): o.get("testo", "") for o in doc.get("obiettivi", []) if isinstance(o, dict)}
    col, fonti = att.get("collegamenti") or {}, att.get("fonti") or {}
    dove = lambda x: f"{Path((fonti.get(x.get('fonte')) or {}).get('file', 'PDF')).name} p. {x.get('pagina')}"   # noqa: E731
    out = [{"tipo": "percorsi", "titolo": p["titolo"], "coppie": p["coppie"], "dove": dove(p),
            "obiettivi": [testi[s] for s in p["obiettivi"] if s in testi]} for p in col.get("percorsi", [])]
    # a percorso's printed attività serves its pairs, as the plan's PdM attività do
    out += [{"tipo": "attivita", "titolo": a, "coppie": p["coppie"], "dove": dove(p), "obiettivi": []}
            for p in col.get("percorsi", []) for a in p.get("attivita") or [] if isinstance(a, str) and a]
    for c in col.get("coppie", []):
        if c.get("n") is not None:
            out += [{"tipo": "attivita", "titolo": a, "coppie": [c["n"]], "obiettivi": [], "dove": dove(c)} for a in c["attivita"]]
    for c in col.get("crawl", []):
        tipo = "percorsi" if base(c["chiave"]) == PERCORSO else "attivita"
        out.append({"tipo": tipo, "titolo": c.get("titolo") or c["chiave"], "coppie": c["coppie"], "dove": f"crawl {c['chiave']}",
                    "obiettivi": c.get("obiettivi", []) if tipo == "percorsi" else []})
    return out


def _tolti(piano):
    """{record name: (pairs the plan unticks there, obiettivo rows it removes there)}."""
    out = {}
    for pg in piano.get("pagine", []):
        u, r = out.setdefault(nome_pagina(pg), (set(), []))
        for s in pg.get("passi", []):
            c = s.get("campo") or {}
            if c.get("coppia") is not None and s.get("valore") is False:
                u.add(c["coppia"])
            if s.get("fa") == "rimuovi" and isinstance(s.get("riga"), str):
                r.append(s["riga"])
    return out


def analisi(doc, piano, ora=(), adesso=()):
    """{coppie: {n: {percorsi, attivita}}, obiettivi: {sigla: [where]}, estranee: {n: [pages]}, oggi_estranee}.
    `ora`: collegati_ora(), the texts the PdM guide says are linked today (default: none); `adesso`:
    oggi(attuale.json), the links on the portal today (default: none)."""
    coppie = {n: {"percorsi": [], "attivita": []} for n in R.coppie(doc)}
    estranee, oggi_estranee = {}, {}
    obiettivi = {o["sigla"]: [] for o in doc.get("obiettivi", [])}

    def segna(testo, dove):
        for o in doc.get("obiettivi", []):
            if stesso(o["testo"], testo) and dove not in obiettivi[o["sigla"]]:
                obiettivi[o["sigla"]].append(dove)

    for pg in piano.get("pagine", []):
        nome = nome_pagina(pg)
        percorso = base(pg["chiave"]) == PERCORSO
        for s in pg.get("passi", []):
            c = s.get("campo") or {}
            n = c.get("coppia")
            if n is not None and s.get("valore") is True:
                if n not in coppie:
                    estranee.setdefault(n, []).append(f"{pg['chiave']} «{nome}»")
                    continue
                tipo = "percorsi" if percorso else "attivita"
                if nome not in coppie[n][tipo]:
                    coppie[n][tipo].append(nome)
            if not percorso:
                continue
            if s.get("fa") == "obiettivo" and isinstance(s.get("valore"), str):
                segna(s["valore"], f"percorso «{nome}» (added)")
            elif c.get("n") == OBIETTIVO_N and c.get("riga") and s.get("valore") is True:
                segna(c["riga"], f"percorso «{nome}» (ticked)")
    percorsi = [pg for pg in piano.get("pagine", []) if base(pg["chiave"]) == PERCORSO]
    for pg in piano.get("pagine", []):
        if base(pg["chiave"]) != ATTIVITA:
            continue
        p = percorso_di(pg, percorsi)
        nome = nome_pagina(pg)
        for n, v in coppie.items():
            if p and nome_pagina(p) in v["percorsi"] and nome not in v["attivita"]:
                v["attivita"].append(nome)
    for t in ora:
        segna(t, f"linked today ({PDM_GUIDA}: «c'è già»)")
    tolti = _tolti(piano)
    for x in adesso:
        via, rimossi = set(), []
        for nome, (u, r) in tolti.items():   # the plan's record names today's title by words it contains
            if contiene(nome, x["titolo"]):
                via |= u
                rimossi += r
        for n in x["coppie"]:
            if n in via:
                continue
            if n not in coppie:
                oggi_estranee.setdefault(n, []).append(f"«{x['titolo']}» ({x['dove']})")
            # one record once, whoever names it (the plan, the print, the crawl; a printed title may be cut)
            elif not any(contiene(v, x["titolo"]) or contiene(x["titolo"], v) for v in coppie[n][x["tipo"]]):
                coppie[n][x["tipo"]].append(f"{x['titolo']} (today, {x['dove']})")
        for t in x["obiettivi"]:
            if not any(stesso(t, r) for r in rimossi):
                segna(t, f"percorso «{x['titolo']}» (today, {x['dove']})")
    return {"coppie": coppie, "obiettivi": obiettivi, "estranee": estranee, "oggi_estranee": oggi_estranee}


def errori(a):
    out = []
    for n, v in a["coppie"].items():
        if not v["percorsi"]:
            out.append(f"pair {n}: on no PdM percorso")
        if not v["attivita"]:
            out.append(f"pair {n}: on no activity (initiative, scheda, PdM attività)")
    out += [f"obiettivo {s}: reaches no PdM percorso" for s, dove in a["obiettivi"].items() if not dove]
    out += [f"pair {n} is ticked ({', '.join(p[:3])}) but is not in the RAV" for n, p in a["estranee"].items()]
    return out


def note(a):
    """What the portal links today that the RAV lacks: not the plan's doing, so a note, not an incoherence."""
    return [f"note: pair {n} is linked today ({', '.join(p[:3])}) but is not in the RAV"
            for n, p in (a.get("oggi_estranee") or {}).items()]


def rapporto(doc, a):
    righe = [f"RAV {doc.get('anno')}: {len(a['coppie'])} pairs, {len(a['obiettivi'])} obiettivi di processo", ""]
    for n, v in a["coppie"].items():
        righe.append(f"  pair {n}: percorsi {', '.join(v['percorsi']) or '—'}; {len(v['attivita'])} activities")
    for s, dove in a["obiettivi"].items():
        righe.append(f"  {s}: {'; '.join(dove) or '—'}")
    return "\n".join(righe)


def risposte(argv):
    import domande as dm
    if "--non-so" in argv:
        return {}
    files = [x for x in argv if x.endswith(".json")]
    return dm.carica_risposte(files[0]) if files else dm.inventate()


def main(argv):
    doc = R.carica()
    if doc is None:
        sys.exit(f"manca: {R.FILE} (the RAV as data: portale/rav.py)")
    err = R.errori(doc)
    if err:
        sys.exit("\n".join(err))
    import piano
    p, problemi = piano.genera(risposte(argv))
    if problemi:
        sys.exit(f"the plan has {len(problemi)} problem(s): python3 portale/piano check")
    import attuale
    att = attuale.carica()
    if att is not None and attuale.errori(att):
        sys.exit("attuale.json has problems: python3 portale/attuale.py")
    a = analisi(doc, p, collegati_ora(), oggi(att, doc))
    print(rapporto(doc, a))
    e = errori(a)
    print()
    for line in note(a):
        print(line)
    for line in e:
        print(line)
    print(f"{len(e)} incoherence(s)")
    sys.exit(1 if e else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
