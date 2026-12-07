#!/usr/bin/env python3
"""The drafting work file: everything Claude needs to write one area's guide, questions, recipe and
dictionary entries for a school (SKILL.md, phase «Stesura»), in one place, read from the school's
folder and the engine. Writes nothing on the portal; reads nothing from it.

An area is one guide (materiale/guida-compilazione/<area>.md) and the pages it fills (AREE). For each
page the work file lists how to open it, its boxes (kind, label, group, limit, required, choices, what
the school has there now), its voci, what its own Salva refuses (the engine's bench), the portal's
known defects there, and the dictionary entry each box has now (the school's, the engine's default, or
none). Then a skeleton of the dictionary entries still missing, as JSON for dizionario_scuola.json: each
with an empty "fa" the check refuses until it is decided.

With the school's attuale.json (attuale.py: the current PTOF), each page also shows what the school
wrote there today and where it was read (the crawl's box, or the PDF's section and pages), to quote
in the guide for what stays (`<!--oggi:KEY-->`, held word for word by `catalogo.py check`); and the
boxes the portal requires that are empty today, each with a question skeleton for domande/<area>.json
(or a dictionary `lascia` with its `nota`).

    python3 portale/bozza.py                 every area, its pages, and how many boxes still lack an entry
    python3 portale/bozza.py AREA [--out F]  the work file for one area (default: stdout)
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import scuola  # noqa: E402
import catalogo  # noqa: E402
import dizionario  # noqa: E402

# area: (what it is, the page globs it fills). The guide is <area>.md, the questions domande/<area>.json,
# the recipe piano/<area>.json: the names the source school uses (its guides are the reference).
AREE = {
    "territorio": ("Progetti in raccordo con il territorio", ["curricolo/20"]),
    "internazionalizzazione": ("Internazionalizzazione", ["curricolo/17"]),
    "benessere": ("Benessere a scuola e prevenzione disagio e fragilità", ["curricolo/19"]),
    "inclusione": ("Inclusione", ["curricolo/09", "curricolo/09/*"]),
    "continuita-orientamento": ("Continuità/Orientamento", ["curricolo/16", "curricolo/16/*"]),
    "ampliamento": ("Ampliamento dell'offerta formativa", ["curricolo/06", "curricolo/06/*"]),
    "scheda-attivita": ("La scheda attività sotto le voci con «Lista attività»", ["curricolo/scheda-attivita"]),
    "piano-di-miglioramento": ("Piano di miglioramento", ["scelte-strategiche/04", "scelte-strategiche/04/*"]),
    "innovazione": ("Principali elementi di innovazione", ["scelte-strategiche/05", "scelte-strategiche/05/*"]),
    "pnrr": ("Iniziative PNRR (Missione 1.4)", ["scelte-strategiche/07", "scelte-strategiche/07/*"]),
    "reti-convenzioni": ("Reti e Convenzioni attivate", ["modello-organizzativo/04", "modello-organizzativo/04/*"]),
    "formazione-docenti": ("Piano di formazione del personale docente",
                           ["modello-organizzativo/05", "modello-organizzativo/05/*"]),
    "modello-organizzativo": ("Modello organizzativo e Organizzazione Uffici",
                              ["modello-organizzativo/02", "modello-organizzativo/03"]),
    "pubblicazione": ("Gestisci piano: Genera PTOF, Approva e pubblica", ["home/gestione"]),
    "ritocchi": ("Le altre pagine: piccoli ritocchi, o niente da fare",
                 ["curricolo/02", "curricolo/03", "curricolo/04", "curricolo/04/*", "curricolo/07", "curricolo/07/*",
                  "curricolo/08", "curricolo/08/*", "curricolo/15", "curricolo/15/*", "curricolo/18", "curricolo/18/*",
                  "modello-organizzativo/06", "modello-organizzativo/06/*", "modello-organizzativo/07",
                  "scelte-strategiche/02", "scelte-strategiche/03", "scelte-strategiche/08", "scuola-contesto/*",
                  "home", "home/storico-piano", "monitoraggio/*"]),
}


def area_di(key):
    """The area a page belongs to (the first whose globs match), or None."""
    b = catalogo.base_key(key)
    return next((a for a, (_, gg) in AREE.items() if any(dizionario.glob(g, b) for g in gg)), None)


def pagine(area, recs):
    return [k for k in recs if "#" not in k and area_di(k) == area]


def salva_portale():
    """What each page's own Salva refuses on the page emptied: the portal's rules (dizionario.py)."""
    return dizionario.salva_del_portale()


def difetti_di(key):
    try:
        import difetti
    except ImportError:   # pragma: no cover
        return []
    return [d for d in difetti.DIFETTI if d["pagina"] == key]


def _scelte(f):
    if f.get("righe") and len(f["righe"]) > 1:
        return "rows: " + " · ".join(f["righe"][:12]) + (" …" if len(f["righe"]) > 12 else "")
    if f.get("opt"):
        o = [x if isinstance(x, str) else x.get("t") or x.get("v") or "" for x in f["opt"]]
        return "options: " + " · ".join(o[:12]) + (" …" if len(o) > 12 else "")
    return ""


def _ora(f):
    """What the school has in the box now, as the crawl read it (empty on a page from the generic structure)."""
    bits = []
    if f.get("k") in ("checkbox", "radio") and f.get("x"):
        bits.append(f"{f.get('on', 0)} of {f['x']} ticked")
    if f.get("len"):
        bits.append(f"{f['len']} characters")
    if f.get("pieni"):
        bits.append(f"{f['pieni']} filled")
    return ", ".join(bits)


ESTRATTO = 300   # characters of a text the school has today shown in the work file


def _oggi_campo(att, key, f):
    """The opening of what the school has in a box today, per attuale.json (crawl), else ''."""
    pg = ((att or {}).get("pagine") or {}).get(key) or {}
    import attuale
    nome = attuale.nome_campo(f)
    v = [c["valore"] for c in pg.get("campi", []) if c["campo"] == nome]
    t = [s.get("riga") or "✓" for s in pg.get("spunte", []) if s["campo"] == nome]
    if v:
        return "«" + " ".join(" / ".join(v).split())[:40] + "…»" if len(" / ".join(v)) > 40 else "«" + " / ".join(v) + "»"
    return f"{len(t)} ticked today" if t else ""


def oggi_pagina(att, key, rec, area):
    """The page's part of the current PTOF (attuale.json) and its required boxes empty today."""
    import attuale
    L = []
    if att:
        testi = attuale.testi_di(att, key)
        if testi:
            L += ["Today (attuale.json): what the school has here, to keep or quote. A quote in the guide carries "
                  f"`<!--oggi:{key}-->` (or `#<box>`) after it and must be word for word.", ""]
            for t, dove in testi:
                t = " ".join(t.split())
                L.append(f"- {dove}: «{t[:ESTRATTO]}{'…' if len(t) > ESTRATTO else ''}»")
            L.append("")
    vuoti = [f for f in rec.get("campi", []) if dizionario.vuoto_obbligatorio(f) and f.get("vis") is not False]
    def deciso(f):
        e = dizionario.entry_for(key, f) or {}
        return e.get("fa") in ("testo", "sua", "portale") or e.get("fa") == "lascia" and (e.get("nota") or "").strip()
    da_fare = [f for f in vuoti if not deciso(f)]
    if da_fare:
        L += [f"Required and empty today ({len(da_fare)}): write each in the guide (a text, or a question for a fact only "
              "the school knows), or leave it with the dictionary's `lascia` and a `nota` saying why "
              "(`catalogo.py check` refuses a `lascia` with none). Question skeletons:", "", "```json"]
        for f in da_fare:
            q = {"id": f"{area[:3]}-{(f.get('n') or f.get('id') or 'campo').split('.')[-1].split('[')[0].lower()}",
                 "domanda": "", "tipo": "testo", "nota": f"{key} «{f.get('l') or f.get('n')}»: required, empty today."}
            L.append(dizionario_testo(q))
        L += ["```", ""]
    return L


def _voce_entry(key, it):
    e = dizionario.entry_for(key, it)
    if not e:
        return "—"
    return f"{e['fa']} ({e['fonte']})" + (" [engine default]" if e["fonte"].startswith("motore:") else "")


def scheletro(key, rec, guida):
    """The dictionary entries still missing on a page, as dizionario_scuola.json wants them: one per
    field name (or label, or group) and one per voce, "fa" left empty for Claude to decide."""
    out, visti = [], set()
    for it in dizionario.items(rec):
        if dizionario.entry_for(key, it):
            continue
        if "voce" in it:
            campo = "voce:" + it["voce"]
        elif it.get("n"):
            campo = it["n"]
        elif it.get("id"):
            campo = "id:" + it["id"]
        elif it.get("l"):
            campo = "l:" + it["l"]
        else:
            campo = "g:" + (it.get("g") or "")
        if campo in visti:
            continue
        visti.add(campo)
        out.append({"campo": campo, "fa": "", "fonte": f"{guida}#", "nota": it.get("l") or it.get("g") or ""})
    return out


def lavoro(area):
    if area not in AREE:
        sys.exit(f"area «{area}»: one of {', '.join(AREE)}")
    titolo, _ = AREE[area]
    recs = catalogo.stored()
    keys = pagine(area, recs)
    guida = f"{area}.md"
    come = {k: c for k, c, _ in catalogo.PAGINE}
    salva = salva_portale()
    f = scuola.fatti()
    L = [f"# Stesura: {titolo} ({area})", "",
         f"School: {f.get('nome')} ({f.get('codice')}). Write, in this order (SKILL.md, «Stesura»):", "",
         f"1. the guide `materiale/guida-compilazione/{guida}` (Italian, for the school: what goes in each box, "
         "every fact only the school knows as `[…]<!--q:id-->`);",
         f"2. its questions `portale/domande/{area}.json` (domande/formato.py);",
         f"3. its recipe `portale/piano/{area}.json` with `\"fonte\": \"{guida}\"` (piano/formato.py);",
         "4. its pages' entries in `portale/dizionario_scuola.json` (dizionario_formato.py; skeleton below);",
         f"5. the gate: `catalogo.py check --pagina` on each page below, `domande check`, `piano check`, "
         "`coerenza.py` once the PdM and the activities are in.", ""]
    import rav
    letto = rav.carica()
    doc = rav.valido(letto)
    if doc:
        L += ["## The RAV (rav.json)", ""]
        L += [f"- pair **{c['n']}** ({c['area']}): {c['priorita']} — traguardo: {c['traguardo']}" for c in doc.get("coppie", [])]
        L += [f"- {o['sigla']} ({o['area']}; pairs {', '.join(map(str, o['coppie']))}): {o['testo']}" for o in doc.get("obiettivi", [])]
        L.append("")
        if area == "piano-di-miglioramento":
            L += ["A first draft of the four from this RAV: `portale/stesura_pdm.py gruppi` shows the percorsi it would "
                  "make, `portale/stesura_pdm.py scrivi` writes the guide, questions, recipe and entries; then read it "
                  "with the school and rewrite it.", ""]
    elif letto is not None:
        L += ["## The RAV", "", "rav.json has problems: `portale/rav.py` lists them; correct it first.", ""]
    else:
        L += ["## The RAV", "", "No rav.json yet: read the school's RAV first (portale/rav.py says the format).", ""]
    import attuale
    att = attuale.valido(attuale.carica())
    if att:
        fonti = att.get("fonti") or {}
        L += ["## The current PTOF (attuale.json)", "",
              f"Read {att.get('letto')}: " + "; ".join(f"{x.get('file')}" + (f", {x.get('pagine')} pages" if x.get("tipo") == "pdf" else "")
                                                     for x in fonti.values()) + ".", ""]
    elif attuale.carica() is not None:
        L += ["## The current PTOF", "", "attuale.json has problems: `portale/attuale.py` lists them; correct it first.", ""]
    else:
        L += ["## The current PTOF", "", "No attuale.json yet: `portale/attuale.py leggi` reads the crawl's values and "
              "the PTOF's PDF (the four area files, or the published one, with the person's OK to download it).", ""]
    lista = False
    for key in keys:
        rec = recs[key]
        gen = " (generic structure: no school data; the run's drift gate checks it)" if rec.get("origine") == "struttura" else ""
        L += [f"## {key}{gen}", "", f"Open: {come.get(key, '(a record of a list: see its list page)')}", ""]
        for n in rec.get("note") or []:
            L.append(f"> {n}")
        if rec.get("note"):
            L.append("")
        if rec.get("campi"):
            L += ["| Box | Kind | Label | Group | Limit | Req. | Choices | Now | Entry |", "|---|---|---|---|---|---|---|---|---|"]
            for c in rec["campi"]:
                cella = lambda s: str(s or "").replace("|", "/").replace("\n", " ")[:80]  # noqa: E731
                L.append(f"| `{cella(c.get('n') or c.get('id'))}` | {c.get('k', '')} | {cella(c.get('l'))} | {cella(c.get('g'))} "
                         f"| {dizionario.limite(c) or ''} | {'yes' if c.get('req') else ''} | {cella(_scelte(c))} "
                         f"| {cella(', '.join(x for x in (_ora(c), _oggi_campo(att, key, c)) if x))} "
                         f"| {_voce_entry(key, c)} |")
            L.append("")
        if rec.get("voci"):
            L += ["(voce keys written with ¦ for | in this table)", "",
                  "| Voce | Label | Activity list | Now | Entry |", "|---|---|---|---|---|"]
            for v in rec["voci"]:
                lista = lista or bool(v.get("lista"))
                oggi = next((x.get("valore", "") for x in (((att or {}).get("pagine") or {}).get(key) or {}).get("voci", [])
                             if x["voce"] == v["k"]), "")
                oggi = " ".join(oggi.split())
                ora = ", ".join(x for x in (v.get("stato") or "", f"{v['len']} characters" if v.get("len") else "",
                                            f"«{oggi[:40]}…»" if len(oggi) > 40 else f"«{oggi}»" if oggi else "") if x)
                L.append(f"| `{v['k'].replace('|', '¦')}` | {v['l']} | {'yes' if v.get('lista') else ''} | {ora} "
                         f"| {_voce_entry(key, {'voce': v['k'], 'l': v['l']})} |")
            L.append("")
        L += oggi_pagina(att, key, rec, area)
        sv = salva.get(key) or {}
        if sv.get("obbligatori"):
            L += ["Salva refuses the page emptied with (the portal's own rules, tried on the engine's bench; "
                  "the guide answers each, the dictionary's `salva`): " + " · ".join(m.rstrip(" ;") for m in dict.fromkeys(sv["obbligatori"])), ""]
        for d in difetti_di(key):
            L += [f"Portal defect: {d['titolo']}. {d['effetto']}", ""]
        sk = scheletro(key, rec, guida)
        if sk:
            L += [f"Skeleton ({len(sk)} entries still missing):", "", "```json",
                  dizionario_testo({key: sk}), "```", ""]
    if lista:
        L += ["## The scheda attività", "",
              "Voci with an activity list are ticked by saving a scheda under them (piano/formato.py, "
              "`\"tipo\": \"scheda\"`): its boxes are those of `curricolo/scheda-attivita` (area scheda-attivita), "
              "required Titolo, Classe, Descrizione, Risultati attesi.", ""]
    return "\n".join(L) + "\n"


def dizionario_testo(d):
    import dizionario_formato
    return dizionario_formato.testo_json(d)


def elenco():
    recs = catalogo.stored()
    lac = dizionario.lacune(recs)
    fuori = [k for k in recs if "#" not in k and area_di(k) is None]
    for a, (titolo, _) in AREE.items():
        ks = pagine(a, recs)
        n = sum(len(lac.get(k, [])) for k in ks)
        print(f"{a:24} {len(ks):2} page(s), {n:4} box(es) with no entry  {titolo}")
    if fuori:
        print("pages in no area:", ", ".join(fuori))


def main(argv):
    if not argv:
        elenco()
        return
    testo = lavoro(argv[0])
    if "--out" in argv:
        if argv.index("--out") + 1 >= len(argv):
            sys.exit("--out wants a file")
        out = Path(argv[argv.index("--out") + 1])
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(testo)
    else:
        sys.stdout.write(testo)


if __name__ == "__main__":
    main(sys.argv[1:])
