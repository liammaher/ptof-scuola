#!/usr/bin/env python3
"""Discovery: the folder of a school the engine has never seen (step 2 of «one plugin for every
school»). Read-only on the portal: nothing here saves, uploads or sends anything there.

    python3 portale/scopri.py nuova CODICE "NOME" [--cartella DIR]
        write DIR/scuola/ (default: the current folder, the user's PTOF folder): scuola.json, the
        portal's pages as the engine knows them (its generic structure: fields, labels, limits,
        voci, with no school's data), empty tables for the dictionary, empty domande/ and piano/,
        a stub map. Refuses a folder that already holds a school, and a code that is not a codice
        meccanografico. CODICE and NOME are read in Scelta contesto (dove.js lists them: `contesti`)
    python3 portale/scopri.py importa [EXPORT]
        the school's own crawl (crawl.js: SIDI.crawl on each page, then the export) into its
        folder: catalogo.py import run on the school found (scuola.py). EXPORT: the file, or the
        newest ~/Downloads/sidi-catalogo-*.json; refused if it holds a page the giro doesn't list (left
        in the browser by another crawl: SIDI.catalogoSvuota() first). When the pane drops the download, the text parts
        (SIDI.catalogoTesto) go through `catalogo.py ricostruisci FILE…` first
    python3 portale/scopri.py giro
        the discovery crawl's pages, in order: each menu page with the SIDI.go calls that open it (a
        page load between two, the loader again after each, then SIDI.crawl(key)). The detail forms
        open only through a record of the school's: they keep the generic structure, and the run's
        drift gate checks each before it is filled
    python3 portale/scopri.py stato [--pagine]
        what the school's folder holds and what is still to write: pages crawled from its portal
        or only the generic structure, the dictionary, questions and recipes, guides; --pagine:
        each page, «fatta» (every box has a dictionary entry) or «manca» and how many boxes

Where the generic structure comes from: portale/struttura/ beside the engine (the plugin built with
`plugin/build.py --motore` ships it: esporta_motore.pulisci's pages, the school's data out, held by
the export's leak check); in the source repository, built from its catalogue the same way.

What discovery leaves to Claude and the person who helps the school (the next slices of step 2):
the guides, the questions and the recipes, written as data (domande/formato.py, piano/formato.py)
from the school's RAV, its current PTOF and the crawl.
"""
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

MOTORE = Path(__file__).resolve().parent
CODICE = re.compile(r"^[A-Z]{4}\d[A-Z0-9]{5}$")

DIZIONARIO_VUOTO = {"formato": 1, "nota": "This school's tables for the dictionary (portale/dizionario.py says what each "
                    "means; portale/dizionario_formato.py how they are written). Written by discovery, empty: "
                    "each page's entries are written with its guide (portale/bozza.py)",
                    "dizionario": {}, "voci_guida": {}, "allegati": {}, "salva": {}, "non_provabili": {}}

MAPPA_VUOTA = """# La mappa del portale

Scritta con le guide. Le pagine del portale, come le legge il motore, sono in
`portale/catalogo/pagine/`; `python3 portale/scopri.py stato` dice cosa manca.
"""


def struttura():
    """{key: page} of the portal's generic structure."""
    d = MOTORE / "struttura"
    if d.is_dir():
        return {json.loads(p.read_text())["key"]: json.loads(p.read_text()) for p in sorted(d.glob("*.json"))
                if not p.name.startswith("_")}
    # the source repository: built from its own catalogue (beside the engine, never the school
    # scuola.py finds: the build's folder or $PTOF_SCUOLA must not change what ships)
    import esporta_motore
    pagine = sorted((MOTORE / "catalogo" / "pagine").glob("*.json"))
    return {r["key"]: esporta_motore.pulisci(r) for r in (json.loads(p.read_text()) for p in pagine)}


def menu_struttura():
    """The portal's side menu as the engine read it ({path: {"t", "dove"}}): the same for every school.
    In the plugin, struttura/_menu.json; in the source repository, its own catalogue's menu.json."""
    for p in (MOTORE / "struttura" / "_menu.json", MOTORE / "catalogo" / "menu.json"):
        if p.is_file():
            return json.loads(p.read_text())
    return {}


def nome_file(key):
    return key.replace("/", "_").replace("#", "--") + ".json"


def scrivi_struttura(dest):
    """The generic pages into dest (the plugin build's portale/struttura/)."""
    dest.mkdir(parents=True, exist_ok=True)
    pagine = struttura()
    for key, p in pagine.items():
        (dest / nome_file(key)).write_text(json.dumps(p, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    menu = menu_struttura()
    if menu:
        (dest / "_menu.json").write_text(json.dumps(menu, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    import bozza   # what each page's own Salva refuses, as the engine's bench tried it (the drafting work file)
    salva = bozza.salva_portale()
    if salva:
        (dest / "_salva.json").write_text(json.dumps(salva, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    return len(pagine)


def nuova(codice, nome, cartella):
    codice, nome = codice.strip().upper(), " ".join(nome.split())
    nome = re.sub(rf"^{re.escape(codice)}\s*[-–]\s*", "", nome, flags=re.I)   # as Scelta contesto lists it
    if not CODICE.match(codice):
        sys.exit(f"«{codice}» is not a codice meccanografico (four letters, a digit, five letters or digits)")
    if not nome:
        sys.exit("the school's name is empty: ask them its name")
    if any(CODICE.match(w) for w in re.split(r"[^A-Z0-9]+", nome.upper())):   # Scelta contesto lists codes only
        sys.exit(f"«{nome}» holds a code, not the school's name: the portal shows no name, ask them")
    radice = Path(cartella).expanduser().resolve() / "scuola"
    if (radice / "scuola.json").exists():
        sys.exit(f"{radice} already holds a school ({json.loads((radice / 'scuola.json').read_text()).get('codice')}): "
                 "nothing written")
    pagine = struttura()
    if not pagine:
        sys.exit("no generic structure beside the engine (portale/struttura/): the plugin was built without it")
    oggi = time.strftime("%Y-%m-%d")
    cat = radice / "portale" / "catalogo" / "pagine"
    cat.mkdir(parents=True, exist_ok=True)
    for key, p in pagine.items():
        p = dict(p, origine="struttura")
        (cat / nome_file(key)).write_text(json.dumps(p, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    for d in ("domande", "piano"):
        (radice / "portale" / d).mkdir(parents=True, exist_ok=True)
    (radice / "portale" / "dizionario_scuola.json").write_text(json.dumps(DIZIONARIO_VUOTO, ensure_ascii=False, indent=1) + "\n")
    (radice / "materiale" / "guida-compilazione").mkdir(parents=True, exist_ok=True)
    (radice / "mappa-sidi.md").write_text(MAPPA_VUOTA)
    fatti = {"codice": codice, "nome": nome, "percorsi_nuovi": {}, "reti_nuove": {}, "parole_chiave": [],
             "scoperta": {"data": oggi, "pagine": "struttura"}}
    (radice / "scuola.json").write_text(json.dumps(fatti, ensure_ascii=False, indent=1) + "\n")
    print(f"scuola: {nome} ({codice}), in {radice}: {len(pagine)} pages from the generic structure. "
          "Next: the crawl of its own pages (SIDI.crawl on each), then scopri.py importa")
    return radice


def giro():
    """[{key, apri: [SIDI.go(…), …]}] for the pages a menu link opens (catalogo.PAGINE)."""
    import catalogo
    out = []
    for key, come, perche in catalogo.PAGINE:
        passi = re.sub(r" \(.*\)$", "", come).split("; ")
        if not perche and all(re.fullmatch(r"SIDI\.go\('[a-z0-9/-]+'\)", x) for x in passi):
            out.append({"key": key, "apri": passi})
    return out


def _con_scuola(argv):
    """Run an engine command on the school found (its own process: scuola.py resolves at import)."""
    import scuola
    scuola.richiedi()
    env = dict(os.environ, PTOF_SCUOLA=str(scuola.RADICE), PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run([sys.executable, *argv], env=env).returncode


def importa(args):
    # the export holds every page the browser kept: only the giro's pages are this school's crawl
    # (a page left from another school's crawl in the same browser would bring its records here)
    if args:
        export = Path(args[0])
    else:
        trovati = sorted((Path.home() / "Downloads").glob("sidi-catalogo-*.json"), key=lambda p: p.stat().st_mtime)
        if not trovati:
            sys.exit("no ~/Downloads/sidi-catalogo-*.json: in the browser SIDI.allow('catalogo'); SIDI.catalogoEsporta()")
        export = trovati[-1]
        print(f"the newest export in Downloads: {export.name}")
    try:
        dati = json.loads(export.read_text())
        chiavi = [p.get("key") for p in dati.get("pagine", [])]
    except (OSError, ValueError, AttributeError) as e:
        sys.exit(f"{export}: not a crawl export ({e.__class__.__name__}): nothing imported")
    # whose crawl: the export names no school, but its pages hold codici (Scelta contesto's address,
    # the plessi); none of them this school's: refused
    import scuola
    altrui = scuola.altra_scuola(dati)
    if altrui:
        sys.exit(f"{export.name}: its pages name {', '.join(altrui[:3])}, never {scuola.codice()}: another "
                 "school's crawl? Nothing imported. Crawl this school's pages and export them again")
    nominati = re.findall(r"[A-Z]{4}\d[A-Z0-9]{5}", json.dumps(dati, ensure_ascii=False))
    if not nominati:
        print(f"note: {export.name} names no codice meccanografico (Scelta contesto's page not in it): "
              "make sure it is this school's crawl")
    fuori = sorted(set(chiavi) - {g["key"] for g in giro()})
    if fuori:
        sys.exit(f"{export.name}: {len(fuori)} page(s) not of the discovery crawl ({', '.join(fuori[:5])}…): "
                 "nothing imported. In the browser SIDI.catalogoSvuota(), then the giro again")
    rc = _con_scuola([str(MOTORE / "catalogo.py"), "import", str(export)])
    if rc:
        sys.exit(rc)
    import scuola
    fatti = scuola.fatti()
    pagine = list((scuola.CATALOGO / "pagine").glob("*.json"))
    generiche = sum(1 for p in pagine if json.loads(p.read_text()).get("origine") == "struttura")
    fatti.setdefault("scoperta", {})["pagine"] = "struttura" if generiche == len(pagine) else (
        "portale" if not generiche else f"portale, {generiche} ancora dalla struttura")
    fatti["scoperta"]["importata"] = time.strftime("%Y-%m-%d")
    scuola.SCHEDA.write_text(json.dumps(fatti, ensure_ascii=False, indent=1) + "\n")


def stato(pagine_tutte=False):
    import scuola
    scuola.richiedi()
    f = scuola.fatti()
    pagine = [json.loads(p.read_text()) for p in sorted((scuola.CATALOGO / "pagine").glob("*.json"))]
    generiche = [p["key"] for p in pagine if p.get("origine") == "struttura"]
    import dizionario
    voci = sum(len(v) for v in dizionario.DIZIONARIO.values()) if isinstance(dizionario.DIZIONARIO, dict) else 0
    mod = {d: sorted(p.name for p in (scuola.PORTALE / d).glob("*") if p.suffix in (".py", ".json")
                     and p.stem not in ("__init__", "__main__", "formato")) for d in ("domande", "piano")}
    guide = sorted(p.name for p in scuola.GUIDE.glob("*.md")) if scuola.GUIDE.is_dir() else []
    print(f"scuola: {f.get('nome')} ({f.get('codice')}), in {scuola.RADICE}")
    print(f"  pages: {len(pagine)}, {len(pagine) - len(generiche)} crawled from its portal, "
          f"{len(generiche)} only the generic structure")
    import catalogo
    recs = catalogo.stored()
    lac = dizionario.lacune(recs)
    principali = [k for k in recs if "#" not in k]
    print(f"  dictionary: {len(dizionario.DIZIONARIO)} pages, {voci} entries; "
          f"{len(principali) - len(lac)} of {len(principali)} pages with every box answered")
    if pagine_tutte:
        for k in sorted(principali):
            n = len(lac.get(k, []))
            print(f"    {'fatta ' if not n else 'manca '} {k}" + (f"  ({n} box)" if n else ""))
    print(f"  questions: {len(mod['domande'])} module(s); recipes: {len(mod['piano'])} module(s); guides: {len(guide)}")
    da_fare = []
    da_leggere = [k for k in generiche if k in {g["key"] for g in giro()}]   # the rest: the run's drift gate
    if da_leggere:
        da_fare.append(f"the giro: {len(da_leggere)} of its menu pages to crawl, then scopri.py importa")
    if not guide:
        da_fare.append("the guides (materiale/guida-compilazione/), from its RAV and current PTOF")
    if not mod["domande"] or not mod["piano"]:
        da_fare.append("the questions and recipes as data (domande/*.json, piano/*.json)")
    import rav
    doc = rav.carica()
    ha_rav = doc is not None and not rav.errori(doc)
    if doc is None:
        da_fare.append("the RAV as data: portale/rav_sintesi.py leggi --out " + str(rav.FILE) +
                       " (its public sintesi, numbered by the crawl of scelte-strategiche/02)")
    elif not ha_rav:
        da_fare.append("rav.json to correct (portale/rav.py lists its problems)")
    if ha_rav and not any(n.startswith("piano_di_miglioramento.") for n in mod["piano"]):
        da_fare.append("the Piano di Miglioramento: portale/stesura_pdm.py scrivi drafts it from rav.json "
                       "(guide, questions, recipe, entries), to read and rewrite with the school")
    import attuale
    att = attuale.carica()
    att_ok = att is None or not attuale.errori(att)
    if att is None:
        da_fare.append("the current PTOF as data (for the guides' «oggi» quotes, the work file and coerenza.py): portale/attuale.py leggi "
                       "--out " + str(attuale.FILE) + " (the crawl's values and the PTOF's PDF)")
    elif not att_ok:
        da_fare.append("attuale.json to correct (portale/attuale.py lists its problems)")
    elif att.get("senza_valori"):
        da_fare.append(f"{len(att['senza_valori'])} page(s) crawled before values were read (plugin 0.6.5): crawl them again "
                       "for their texts, then attuale.py leggi --sovrascrivi")
    if lac:
        da_fare.append(f"the dictionary: {sum(map(len, lac.values()))} boxes on {len(lac)} pages with no entry "
                       "(portale/bozza.py, the ptof-stesura skill)")
    # ready to fill: its RAV, guides, questions and recipes exist and every box of its pages has an
    # entry (pages still generic are checked by the run's drift gate, page by page); attuale.json is
    # optional, but a broken one is not ready; and then the three checks pass (a catch-all entry, a
    # recipe naming a question that isn't there, a data file that isn't JSON: each fails one of them)
    pronta = bool(guide and mod["domande"] and mod["piano"] and ha_rav and att_ok and not lac)
    if pronta:
        env = dict(os.environ, PTOF_SCUOLA=str(scuola.RADICE), PYTHONDONTWRITEBYTECODE="1")
        for nome, argv in (("domande check", ["domande", "check"]), ("piano check", ["piano", "check"]),
                           ("catalogo.py check", ["catalogo.py", "check"])):
            r = subprocess.run([sys.executable, str(MOTORE / argv[0]), *argv[1:]], env=env, capture_output=True, text=True)
            if r.returncode:
                coda = (r.stdout + r.stderr).strip().splitlines()
                da_fare.append(f"{nome} fails ({coda[-1] if coda else 'exit ' + str(r.returncode)}): run it for the list")
                pronta = False
    print("  next: " + ("; ".join(da_fare) if da_fare else
                        "nothing before the run (domande check, piano check and catalogo.py check pass)"))
    print("pronta: " + ("sì" if pronta else "no"))


def main(argv):
    if argv[:1] == ["nuova"] and len(argv) >= 3:
        cartella = argv[argv.index("--cartella") + 1] if "--cartella" in argv else "."
        env = os.environ.get("PTOF_SCUOLA")
        if env and not (Path(env).expanduser() / "scuola.json").is_file():
            # PTOF_SCUOLA already names the folder about to be made: make it there (scuola.py would stop
            # on it before anything is written)
            if Path(env).name != "scuola" or "--cartella" in argv:
                sys.exit(f"PTOF_SCUOLA={env} holds no school: unset it, or point it at the scuola/ folder to make")
            cartella = str(Path(env).expanduser().parent)
            del os.environ["PTOF_SCUOLA"]
        nuova(argv[1], argv[2], cartella)
    elif argv[:1] == ["importa"]:
        importa(argv[1:])
    elif argv[:1] == ["stato"]:
        stato("--pagine" in argv)
    elif argv[:1] == ["giro"]:
        print(json.dumps(giro(), ensure_ascii=False, indent=1))
    elif argv[:1] == ["struttura"] and len(argv) == 2:   # the plugin build
        print(scrivi_struttura(Path(argv[1])), "pages")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    sys.path.insert(0, str(MOTORE))
    main(sys.argv[1:])
