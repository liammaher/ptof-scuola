#!/usr/bin/env python3
"""A Piano di Miglioramento drafted from the school's rav.json (step 2, slice 4): the files the
ptof-stesura skill writes by hand for the PdM, written from the RAV alone. They are a starting point
for the person who prepares the school, who reads them with the school and rewrites them:

    materiale/guida-compilazione/piano-di-miglioramento.md   the guide, in Italian
    portale/domande/piano_di_miglioramento.json              its questions
    portale/piano/piano_di_miglioramento.json                its recipe (piano/formato.py)
    portale/dizionario_scuola.json                           the three PdM pages' entries and Salva
                                                             answers (the rest of the file is kept)

The grouping rule (decided 7 December 2026):
  1. the RAV's pairs go in two families by their esito area (FAMIGLIE), one new percorso per family
     that has pairs (the portal holds three percorsi at most);
  2. each obiettivo di processo goes on the percorso whose pairs it serves in the largest share (its
     pairs there over the percorso's pairs), a tie to the first;
  3. a percorso left with no obiettivo gets a copy of each obiettivo serving one of its pairs; one
     whose pairs no obiettivo serves joins the other percorso.
Every pair is ticked on a percorso; every obiettivo is added to one in the RAV's own words («Aggiungi
nuovo obiettivo di processo», never Importa). Each percorso gets one attività: its obiettivi are the
description, its pairs' traguardi the expected results (both the RAV's words); who follows it and by
when are asked. Destinatari, Soggetti and the funded initiatives are left for the person preparing the
school, who writes the school's real attività.

The draft states as true only what rav.json says. It never replaces files already there (its own
earlier output included) without --sovrascrivi, and never writes into a school whose dictionary is
still Python. The portal keeps the school's percorsi from earlier years: the crawl of
scelte-strategiche/04 counts them, and a draft that would pass three percorsi is refused (--esistenti N
states the count when the crawl can't).

    python3 portale/stesura_pdm.py gruppi [--rav FILE]          the percorsi it would draft, nothing written
    python3 portale/stesura_pdm.py scrivi [--rav FILE] [--cartella DIR] [--esistenti N] [--sovrascrivi]
                                                                 write the draft (DIR: a school folder;
                                                                 default the school found, scuola.py;
                                                                 FILE: default DIR's rav.json)
"""
import copy
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rav as R  # noqa: E402
import scuola  # noqa: E402

FONTE = "piano-di-miglioramento.md"
MODULO = "piano_di_miglioramento"
MASSIMO_PERCORSI = 3   # «Elenco Percorsi (massimo 3 percorsi)» on scelte-strategiche/04
PAGINA = "scelte-strategiche/04"
PERCORSO = PAGINA + "/percorso"
ATTIVITA = PAGINA + "/attivita"
LIMITE_TITOLO = 256    # titoloPercorso, titoloAttivita

# The families, in the RAV's esito areas (rav.AREE_ESITI), and each one's percorso title
FAMIGLIE = (
    ("Esiti degli apprendimenti",
     ("Risultati scolastici", "Risultati nelle prove standardizzate nazionali", "Competenze chiave europee")),
    ("Benessere, continuità e orientamento",
     ("Risultati di sviluppo e apprendimento nella scuola dell'infanzia", "Risultati a distanza",
      "Esiti in termini di benessere a scuola")),
)
assert sorted(a for _, aree in FAMIGLIE for a in aree) == sorted(R.AREE_ESITI)

# The RAV's process areas as the percorso lists them (piano.AREE_RAV: the area codes)
AREE_RAV = {
    "Curricolo, progettazione e valutazione": "31",
    "Ambiente di apprendimento": "32",
    "Inclusione e differenziazione": "33",
    "Continuità e orientamento": "34",
    "Orientamento strategico e organizzazione della scuola": "35",
    "Sviluppo e valorizzazione delle risorse umane": "36",
    "Integrazione con il territorio e rapporti con le famiglie": "37",
}
assert list(AREE_RAV) == list(R.AREE_PROCESSI)

# Characters a guide text can't carry as it is: a table cell (|), a bracket the engine would read as a
# question ([ ]), a code span (`), HTML (< >)
VIETATI = re.compile(r"[|\[\]`<>]")
Q_QUANDO = "pdm-quando"


class Errore(Exception):
    pass


# ---------------------------------------------------------------- the grouping

def prepara(doc):
    """The RAV checked (Errore with its problems) and normalised for the draft: every text's whitespace
    collapsed (a line break would break the guide's tables and quotes), each area spelt as the portal
    spells it (rav.errori accepts any case and accents)."""
    err = R.errori(doc)
    if err:
        raise Errore("\n".join(err))
    d = copy.deepcopy(doc)
    sp = lambda t: " ".join(str(t).split())  # noqa: E731
    esiti = {R._piega(a): a for a in R.AREE_ESITI}
    processi = {R._piega(a): a for a in AREE_RAV}
    d["anno"] = sp(d["anno"])
    for c in d["coppie"]:
        c.update(area=esiti[R._piega(c["area"])], priorita=sp(c["priorita"]), traguardo=sp(c["traguardo"]))
    for o in d.get("obiettivi") or []:
        o.update(area=processi[R._piega(o["area"])], testo=sp(o["testo"]))
    return d


def _famiglia(area):
    f = R._piega(area)
    return next(i for i, (_, aree) in enumerate(FAMIGLIE) if f in {R._piega(a) for a in aree})


def gruppi(doc):
    """[{"titolo", "coppie": [n…], "obiettivi": [sigla…], "copiati": [sigla…], "uniti": [n…]}] by the rule
    above (`uniti`: pairs no obiettivo serves, joined from the other family)."""
    doc = prepara(doc)
    if not doc.get("obiettivi"):
        raise Errore("rav.json has no obiettivi di processo: a percorso needs at least one")
    per = [{"titolo": t, "coppie": [], "obiettivi": [], "copiati": [], "uniti": []} for t, _ in FAMIGLIE]
    for c in doc["coppie"]:
        per[_famiglia(c["area"])]["coppie"].append(c["n"])
    per = [g for g in per if g["coppie"]]
    for o in doc["obiettivi"]:
        quote = [len(set(o["coppie"]) & set(g["coppie"])) / len(g["coppie"]) for g in per]
        per[quote.index(max(quote))]["obiettivi"].append(o["sigla"])
    for g in per:
        if not g["obiettivi"]:
            g["copiati"] = [o["sigla"] for o in doc["obiettivi"] if set(o["coppie"]) & set(g["coppie"])]
    vuoti = [g for g in per if not g["obiettivi"] and not g["copiati"]]
    for g in vuoti:   # no obiettivo serves its pairs: they join the other percorso
        altro = next(h for h in per if h is not g and (h["obiettivi"] or h["copiati"]))
        altro["coppie"] += g["coppie"]
        altro["uniti"] += g["coppie"]
        per.remove(g)
    for g in per:
        g["coppie"] = [c["n"] for c in doc["coppie"] if c["n"] in g["coppie"]]   # the RAV's order
    return per


def percorsi_sul_portale(cartella=None):
    """How many percorsi the school's PdM holds now (the crawl of scelte-strategiche/04: its «Elenco
    Percorsi» table), or None when that page was never crawled (the generic structure)."""
    p = Path(cartella or scuola.RADICE) / "portale" / "catalogo" / "pagine" / "scelte-strategiche_04.json"
    if p.is_file():
        rec = json.loads(p.read_text())
        if rec.get("origine") == "struttura":
            return None
        t = next((t for t in rec.get("tabelle", []) if any("Elenco Percorsi" in c for c in t.get("col", []))), None)
        return int(t.get("righe") or 0) if t else 0
    return None


# ---------------------------------------------------------------- the texts (Italian)

def _elenco(xs):
    """«a, b e c» («ed» before a word starting with e)."""
    xs = [str(x) for x in xs]
    if len(xs) == 1:
        return xs[0]
    return ", ".join(xs[:-1]) + (" ed " if xs[-1][:1] in "eEèÈ" else " e ") + xs[-1]


NUMERI = ("zero", "un", "due", "tre", "quattro", "cinque", "sei", "sette", "otto", "nove", "dieci", "undici", "dodici",
          "tredici", "quattordici", "quindici", "sedici", "diciassette", "diciotto", "diciannove", "venti")


def _quanti(k):
    return NUMERI[k] if k < len(NUMERI) else str(k)


def _numeri(ns):
    return _elenco(ns)


def _aree(doc, coppie):
    per = R.coppie(doc)
    viste = []
    for n in coppie:
        a = per[n]["area"]
        if a not in viste:
            viste.append(a)
    return viste


def _parole(doc, gs):
    """Every text the draft writes, with what each is (for the check on characters and limits)."""
    out = [(f"percorso «{g['titolo']}»", g["titolo"]) for g in gs]
    out += [(f"pair {c['n']}: {k}", c[k]) for c in doc["coppie"] for k in ("priorita", "traguardo")]
    out += [(f"obiettivo {o['sigla']}", o["testo"]) for o in doc["obiettivi"]]
    return out


def controlla_testi(doc, gs):
    err = [f"{dove}: «{m.group(0)}» can't go in a guide text as it is; correct rav.json or write this "
           f"part by hand" for dove, t in _parole(doc, gs) for m in [VIETATI.search(t)] if m]
    err += [f"{dove}: «{t[:40]}…» is longer than {LIMITE_TITOLO} characters" for dove, t in _parole(doc, gs)[:len(gs)]
            if len(titolo_attivita(t)) > LIMITE_TITOLO]
    return err


def titolo_attivita(titolo):
    return f"Azioni per gli obiettivi di processo: {titolo}"


def motivazione(doc, gs):
    n = len(doc["coppie"])
    primo = (f"Il Piano di Miglioramento discende dalle priorità del Rapporto di Autovalutazione {doc['anno']} "
             f"(coppie priorità-traguardo {_numeri([c['n'] for c in doc['coppie']])})." if n > 1 else
             f"Il Piano di Miglioramento discende dalla priorità del Rapporto di Autovalutazione {doc['anno']} "
             f"(coppia priorità-traguardo {doc['coppie'][0]['n']}).")
    if len(gs) == 2:
        primo += " Due percorsi le perseguono, ognuno con gli obiettivi di processo che il RAV collega alle sue priorità."
    else:
        obs = "gli obiettivi" if len(doc["obiettivi"]) > 1 else "l'obiettivo"
        primo += (f" Un percorso {'le' if n > 1 else 'la'} persegue, con {obs} di processo che il RAV collega "
                  f"{'alle priorità' if n > 1 else 'alla priorità'}.")
    out = [primo]
    for g in gs:
        k = len(g["obiettivi"] or g["copiati"])
        aree = _aree(doc, g["coppie"])
        dove = f"delle aree {_elenco(aree)}" if len(aree) > 1 else f"dell'area {aree[0]}"
        out.append(f"Il percorso «{g['titolo']}» risponde "
                   + (f"alle priorità {dove} (coppie {_numeri(g['coppie'])})" if len(g["coppie"]) > 1 else
                      f"alla priorità {dove} (coppia {g['coppie'][0]})")
                   + (f" e riunisce {_quanti(k)} obiettivi di processo del RAV." if k > 1 else " e riunisce un obiettivo di processo del RAV."))
    return out


def descrizione_percorso(doc, g):
    per = R.coppie(doc)
    uno = len(g["coppie"]) == 1
    out = [f"Il percorso persegue {'la priorità' if uno else 'le priorità'} del RAV {doc['anno']} "
           f"{'della coppia' if uno else 'delle coppie'} {_numeri(g['coppie'])}:"]
    out += [per[n]["priorita"] for n in g["coppie"]]
    return out


def _chiave(t):
    """An obiettivo's text as the run matches it (letters and digits: piano.controlla_obiettivi)."""
    return re.sub(r"[^a-z0-9]", "", R._piega(t))


def obiettivi_di(doc, g):
    """The percorso's obiettivi, a text the RAV repeats (in another area too) once: the run adds it once,
    and coerenza counts it for every sigla with those words."""
    per, visti, out = {o["sigla"]: o for o in doc["obiettivi"]}, set(), []
    for s in g["obiettivi"] or g["copiati"]:
        if _chiave(per[s]["testo"]) not in visti:
            visti.add(_chiave(per[s]["testo"]))
            out.append(per[s])
    return out


def descrizione_attivita(doc, g):
    obs = obiettivi_di(doc, g)
    quali = "gli obiettivi" if len(obs) > 1 else "l'obiettivo"
    return [f"Le azioni dell'anno attuano {quali} di processo del percorso, con le parole del RAV:"] + [o["testo"] for o in obs]


def risultati_attesi(doc, g):
    per = R.coppie(doc)
    uno = len(g["coppie"]) == 1
    return ([f"{'Il traguardo' if uno else 'I traguardi'} del RAV {doc['anno']} per "
             f"{'la priorità' if uno else 'le priorità'} del percorso:"]
            + [per[n]["traguardo"] for n in g["coppie"]])


def q_responsabile(i):
    return f"pdm-responsabile-{i}"


# ---------------------------------------------------------------- the guide

def _quota(paras):
    return "\n>\n".join("> " + p for p in paras)


def _sigle(sigle):
    """«R1-R17» when they are R1…Rn in order, else each one."""
    if len(sigle) > 1 and sigle == [f"R{i}" for i in range(1, len(sigle) + 1)]:
        return f"{sigle[0]}-{sigle[-1]}"
    return _elenco(sigle)


def guida(doc, gs, esistenti, dichiarati=False):
    sigle = [o["sigla"] for o in doc["obiettivi"]]
    copie = [c["n"] for c in doc["coppie"]]
    tutte = "Le coppie " + _numeri(copie) + " sono tutte" if len(copie) > 1 else f"La coppia {copie[0]} è"
    tutti = (f"gli obiettivi {_sigle(sigle)} sono tutti collegati" if len(sigle) > 1 else
             f"l'obiettivo {sigle[0]} è collegato")
    fam = ";\n".join(f"   - «{t}»: {', '.join(aree)}" for t, aree in FAMIGLIE) + "."
    esito = []
    for i, g in enumerate(gs, 1):
        obs = g["obiettivi"] or g["copiati"]
        esito.append(f"- Percorso {i}, «{g['titolo']}»: "
                     + (f"coppie {_numeri(g['coppie'])}" if len(g["coppie"]) > 1 else f"coppia {g['coppie'][0]}")
                     + (f" (la coppia {g['uniti'][0]} viene dall'altra famiglia: nessun obiettivo la serve)"
                        if len(g["uniti"]) == 1 else
                        f" (le coppie {_numeri(g['uniti'])} vengono dall'altra famiglia: nessun obiettivo le serve)"
                        if g["uniti"] else "")
                     + ("; obiettivi " if len(obs) > 1 else "; obiettivo ") + ", ".join(obs)
                     + (" (copiati: nessun obiettivo era più vicino a queste coppie)" if g["copiati"] else "") + ".")
    if esistenti is None:
        portale = ("La pagina del Piano di miglioramento di questa scuola non è stata ancora letta: prima della "
                   "compilazione controlla quanti percorsi ci sono già (il portale ne tiene al massimo tre).")
    else:
        fonte = "Secondo chi ha preparato la bozza, sul portale" if dichiarati else "Sul portale"
        if esistenti:
            gia = "c'è già un percorso" if esistenti == 1 else f"ci sono già {_quanti(esistenti)} percorsi"
            nuovi = "il nuovo" if len(gs) == 1 else f"i {_quanti(len(gs))} nuovi"
            portale = (f"{fonte} {gia} degli anni scorsi: con {nuovi} della bozza diventano {_quanti(esistenti + len(gs))} "
                       "(il massimo è tre). Decidi con la scuola se tenerli accanto ai nuovi o aggiornarli al posto dei nuovi.")
        else:
            portale = f"{fonte} non ci sono percorsi: quelli della bozza sono tutti nuovi."
    righe = [
        "# Guida alla compilazione: Piano di miglioramento",
        "",
        "**Dove:** SIDI > PTOF > Le scelte strategiche > **Piano di miglioramento**.",
        f"**Bozza generata dal RAV {doc['anno']}** (`portale/stesura_pdm.py`, da `rav.json`). Chi prepara la scuola",
        "la rilegge con la scuola e la riscrive dove serve (titoli, descrizioni, attività) prima della compilazione:",
        "questa guida è ciò che il piano scrive sul portale.",
        "",
        "## Perché questa pagina conta",
        "",
        f"Il Piano di Miglioramento dice come la scuola raggiunge i traguardi del RAV {doc['anno']}. Ogni coppia",
        f"priorità-traguardo ({_numeri(copie)}) deve stare in almeno un percorso, e ogni obiettivo di processo",
        f"del RAV ({_sigle(sigle)}) deve essere collegato a un percorso.",
        "",
        "## Come sono stati formati i percorsi",
        "",
        "1. Le coppie del RAV sono divise in due famiglie secondo l'area degli esiti, un percorso per famiglia che ne ha:",
        fam,
        "2. Ogni obiettivo di processo va nel percorso di cui serve la quota più alta di coppie (a parità, nel primo).",
        "3. Un percorso rimasto senza obiettivi riceve una copia di quelli che servono le sue coppie; le coppie che",
        "   nessun obiettivo serve passano all'altro percorso.",
        "",
        *esito,
        "",
        portale,
        "",
        "## Come funziona la pagina",
        "",
        "La pagina principale ha la **Motivazione percorsi scelti** e l'elenco dei percorsi. I percorsi della bozza",
        "sono nuovi. Per ognuno si preme **Aggiungi nuovo percorso**, si scrivono titolo e breve descrizione, si",
        "spuntano le coppie, si aggiungono gli obiettivi di processo uno per uno con **Aggiungi nuovo obiettivo di",
        "processo** (mai **Importa obiettivi dal RAV**), si salva; poi si aggiunge l'attività con **Aggiungi attività**.",
        "",
        "### Aggiornamento del percorso",
        "",
        "Non c'è niente da spuntare: un percorso nuovo non ha questa domanda. Il portale la mostra solo nei",
        "percorsi che vengono dall'anno precedente, con i tre campi Modalità di monitoraggio, Esiti e",
        "Riprogettazione, che qui restano vuoti.",
        "",
        "### I campi delle attività che restano vuoti",
        "",
        "La bozza non spunta Destinatari, Soggetti interni/esterni coinvolti né Collegamento con iniziative",
        "finanziate, e lascia vuote le loro righe di testo: dipendono dalle attività vere della scuola, che chi",
        "prepara la scuola scrive al posto di quella della bozza.",
        "",
        "## Passo 1. La Motivazione percorsi scelti (obbligatoria)",
        "",
        _quota(motivazione(doc, gs)),
        "",
        "Premi **Salva**.",
    ]
    per = {o["sigla"]: o for o in doc["obiettivi"]}
    for i, g in enumerate(gs, 1):
        righe += [
            "",
            f"## Passo {i + 1}. Percorso {i} (nuovo): «{g['titolo']}»",
            "",
            "Nella pagina principale premi " + ("di nuovo " if i > 1 else "") + "**Aggiungi nuovo percorso**.",
            "",
            f"### Titolo del percorso {i}",
            "",
            f"`{g['titolo']}`",
            "",
            f"### Breve descrizione del percorso {i}",
            "",
            _quota(descrizione_percorso(doc, g)),
            "",
            f"### Coppie priorità-traguardo del percorso {i}",
            "",
            "Spunta: " + _elenco([f"**{n}**" for n in g["coppie"]]) + ".",
            "",
            f"### Obiettivi di processo del percorso {i}",
            "",
            "Aggiungili uno per uno con **Aggiungi nuovo obiettivo di processo**, ognuno nella sua area.",
            "",
            "| Area | Obiettivo (testo del RAV) | Coppie nel RAV |",
            "|---|---|---|",
            *[f"| {o['area']} | {o['testo']} | {', '.join(map(str, o['coppie']))} |" for o in obiettivi_di(doc, g)],
            "",
            "Premi **Salva**, poi **Aggiungi attività**.",
            "",
            f"### Attività {i}.1: «{titolo_attivita(g['titolo'])}»",
            "",
            "| Campo | Che cosa mettere |",
            "|---|---|",
            f"| Titolo Attività | `{titolo_attivita(g['titolo'])}` |",
            f"| Tempistica prevista | […]<!--q:{Q_QUANDO}--> |",
            "",
            "**Descrizione**",
            "",
            _quota(descrizione_attivita(doc, g)),
            "",
            "**Responsabile**",
            "",
            f"> […]<!--q:{q_responsabile(i)}-->",
            "",
            "**Risultati attesi**",
            "",
            _quota(risultati_attesi(doc, g)),
        ]
    righe += [
        "",
        f"## Passo {len(gs) + 2}. Controllo finale",
        "",
        "Nella pagina principale controlla che ci "
        + ("siano i due percorsi, ognuno con le sue coppie, i suoi obiettivi di processo e la sua attività. " if len(gs) == 2
           else "sia il percorso, con le sue coppie, i suoi obiettivi di processo e la sua attività. ")
        + f"{tutte} in un percorso; {tutti}.",
        "",
    ]
    return "\n".join(righe)


# ---------------------------------------------------------------- questions, recipe, dictionary

def domande(gs):
    qs = [{"id": Q_QUANDO, "domanda": "Entro quando la scuola conclude le azioni del Piano di miglioramento di quest'anno?",
           "tipo": "testo", "esempio": "giugno 2027",
           "nota": "Every PdM attività's Tempistica prevista. Non so: left empty."}]
    qs += [{"id": q_responsabile(i), "domanda": f"Chi segue le azioni del percorso «{g['titolo']}»?", "tipo": "testo",
            "esempio": "La funzione strumentale per la valutazione",
            "nota": f"Attività {i}.1, Responsabile. Non so: left empty."} for i, g in enumerate(gs, 1)]
    return {"formato": 1, "ordine": 20,
            "nota": "Piano di miglioramento (piano-di-miglioramento.md), drafted from rav.json by stesura_pdm.py: "
                    "when and who for each percorso's attività.",
            "domande": qs}


def _html(paras):
    return {"citazione": list(paras), "html": True}


def ricetta(doc, gs):
    per = {o["sigla"]: o for o in doc["obiettivi"]}
    go = f"SIDI.go('{PAGINA}')"
    pagine = [{"chiave": PAGINA, "passi": [
        {"campo": {"n": "summernoteSottosezione"}, "fa": "html", "valore": _html(motivazione(doc, gs))}]}]
    for g in gs:
        passi = [{"campo": {"n": "titoloPercorso"}, "fa": "testo", "valore": {"frase": g["titolo"]}},
                 {"campo": {"n": "summernote"}, "fa": "html", "valore": _html(descrizione_percorso(doc, g))}]
        passi += [{"campo": {"n": "listaAreePriorita[].prioritaRows[].flagHasPercorso", "coppia": n}, "fa": "spunta",
                   "valore": True} for n in g["coppie"]]
        passi += [{"fa": "obiettivo", "area": AREE_RAV[o["area"]], "valore": o["testo"]} for o in obiettivi_di(doc, g)]
        pagine.append({"chiave": PERCORSO, "apri": [go], "nuovo": "prgpercorso", "passi": passi})
    for i, g in enumerate(gs, 1):
        quando = f"[…]<!--q:{Q_QUANDO}-->"
        chi = f"[…]<!--q:{q_responsabile(i)}-->"
        pagine.append({"chiave": ATTIVITA, "apri": [go, {"nuovo": "prgpercorso", "titolo": g["titolo"]}],
                       "nuovo": "prgattivita", "passi": [
                           {"campo": {"n": "titoloAttivita"}, "fa": "testo", "valore": {"frase": titolo_attivita(g["titolo"])}},
                           {"campo": {"n": "dataAzione"}, "fa": "testo", "valore": {"frase": quando},
                            "se": {"risposta": Q_QUANDO}},
                           {"campo": {"n": "summernoteDesBreAttivita"}, "fa": "html", "valore": _html(descrizione_attivita(doc, g))},
                           {"campo": {"n": "summernoteRespAzione"}, "fa": "html", "valore": _html([chi]),
                            "se": {"risposta": q_responsabile(i)}},
                           {"campo": {"n": "summernoteRisAttesi"}, "fa": "html", "valore": _html(risultati_attesi(doc, g))}]})
    return {"formato": 1,
            "nota": f"Piano di miglioramento ({FONTE}), drafted from rav.json by stesura_pdm.py: the Motivazione, "
                    f"{len(gs)} new percorsi (the RAV's pairs by esito family, each obiettivo where it serves the largest "
                    "share of pairs), one attività under each, opened by its percorso's title.",
            "fonte": FONTE, "pagine": pagine, "niente": {}, "trattenuti": []}


def voci_dizionario():
    lascia = "piano-di-miglioramento.md#I campi delle attività che restano vuoti"
    agg = "piano-di-miglioramento.md#Aggiornamento del percorso"
    E = lambda campo, fa, fonte, nota, **k: {"campo": campo, "fa": fa, "fonte": fonte, "nota": nota, **k}  # noqa: E731
    return {
        PAGINA: [E("summernoteSottosezione", "testo", f"{FONTE}#Passo 1", "the Motivazione, from the RAV")],
        PERCORSO: [
            E("flagAggiornamento", "lascia", agg, "only on a percorso from a previous year: the draft's are new"),
            E("editor-*", "lascia", agg, "the Aggiornamento's three texts: not on a new percorso"),
            E("titoloPercorso", "testo", FONTE, "each percorso's title (its esito family)",
              testi=[r"### Titolo del percorso \d\s+`([^`]+)`"]),
            E("summernote", "testo", FONTE, "each percorso's Breve descrizione: its pairs' priorità"),
            E("listaAreePriorita[].prioritaRows[].flagHasPercorso", "spunta", f"{FONTE}#Passo 2",
              "the RAV pairs of each percorso, by number (`coppia`)", scelte="per riga")],
        ATTIVITA: [
            E("titoloAttivita", "testo", FONTE, "each attività's title", testi=[r"\| Titolo Attività \| `([^`]+)`"]),
            E("dataAzione", "sua", FONTE, "the Tempistica prevista: asked (pdm-quando)"),
            E("checkBoxDest-*", "lascia", lascia, "the Destinatari: the school's real attività say"),
            E("textBoxDest-99", "lascia", lascia, "the Destinatari's own text"),
            E("checkBoxSogg-*", "lascia", lascia, "the Soggetti coinvolti: the school's real attività say"),
            E("textBoxSogg-99", "lascia", lascia, "the Soggetti's own text"),
            E("*Iniz-*", "lascia", lascia, "no funded initiative in the draft"),
            E("summernoteDesBreAttivita", "testo", FONTE, "the percorso's obiettivi, the RAV's words"),
            E("summernoteRespAzione", "sua", FONTE, "who follows the percorso: asked (pdm-responsabile-N)"),
            E("summernoteRisAttesi", "testo", FONTE, "the percorso's traguardi, the RAV's words")],
    }


def breve_nel_banco(cartella):
    """Does the school's own bench (rami.json) have the new percorso's Salva ask for «Breve descrizione»?
    (The portal's generic rules don't: only a school with a bench gets the answer, or the check fails.)"""
    p = Path(cartella) / "portale" / "catalogo" / "rami.json"
    if not p.is_file():
        return False
    sv = (json.loads(p.read_text()).get(PERCORSO + "#nuovo") or {}).get("salva") or {}
    return any(m.startswith("Il campo Breve descrizione") for m in (sv.get("oggi") or []) + (sv.get("obbligatori") or []))


def voci_salva(gs, breve=False):
    p1 = "piano-di-miglioramento.md#{}"
    titolo = ["Il campo Titolo del percorso", p1.format("Titolo del percorso 1"), gs[0]["titolo"]]
    coppia = ["Il percorso deve essere collegato almeno ad una coppia", p1.format("Coppie priorità-traguardo del percorso 1"),
              "Spunta"]
    att = [["Il campo Descrizione Attività", p1.format("Attività 1.1"), "Descrizione"],
           ["Il campo Risultati attesi", p1.format("Attività 1.1"), "Risultati attesi"],
           ["Il campo Titolo Attività", p1.format("Attività 1.1"), "Titolo Attività"]]
    return {
        PERCORSO: [titolo, coppia, ["Indicare se il percorso è stato aggiornato", p1.format("Aggiornamento del percorso"),
                                    "anno precedente"]],
        PERCORSO + "#nuovo": [titolo, ["Il percorso deve essere collegato almeno ad un obiettivo",
                                       p1.format("Obiettivi di processo del percorso 1"),
                                       "Aggiungi nuovo obiettivo di processo"], coppia]
        + ([["Il campo Breve descrizione", p1.format("Breve descrizione del percorso 1"), "Il percorso persegue"]]
           if breve else []),
        ATTIVITA: att, ATTIVITA + "#nuovo": [list(x) for x in att],
    }


# ---------------------------------------------------------------- writing

def bozza(doc, esistenti=None, dichiarati=False):
    """{relative path: text} of the draft, or raises Errore with every reason it can't be drafted.
    `dichiarati`: the count of earlier percorsi was stated by hand (--esistenti), not read."""
    doc = prepara(doc)
    gs = gruppi(doc)
    err = controlla_testi(doc, gs)
    if esistenti is not None and esistenti + len(gs) > MASSIMO_PERCORSI:
        err.append(f"the portal holds {esistenti} percorsi and the draft adds {len(gs)}: more than "
                   f"{MASSIMO_PERCORSI}. Update the school's percorsi by hand (the ptof-stesura skill), or state "
                   "--esistenti once the school has removed some")
    if err:
        raise Errore("\n".join(err))
    j = lambda x: json.dumps(x, ensure_ascii=False, indent=1) + "\n"  # noqa: E731
    return {
        f"materiale/guida-compilazione/{FONTE}": guida(doc, gs, esistenti, dichiarati),
        f"portale/domande/{MODULO}.json": j(domande(gs)),
        f"portale/piano/{MODULO}.json": j(ricetta(doc, gs)),
    }


def scrivi(doc, cartella, esistenti=None, sovrascrivi=False, dichiarati=False):
    """Write the draft into a school folder; returns the paths written. Refuses (Errore, nothing written)
    a file already there without `sovrascrivi`, a Python module of the same name, a Python dictionary."""
    cartella = Path(cartella)
    file = bozza(doc, esistenti, dichiarati)
    diz = cartella / "portale" / "dizionario_scuola.json"
    err = []
    if (cartella / "portale" / "dizionario_scuola.py").exists():
        err.append(f"{diz.parent / 'dizionario_scuola.py'}: the school's dictionary is Python; convert it first "
                   "(dizionario_formato.py esporta) or add the PdM entries by hand")
    for rel in file:
        p = cartella / rel
        if p.exists() and not sovrascrivi:
            err.append(f"{p} is there already (--sovrascrivi replaces it: read it first, it may be written by hand)")
        if p.suffix == ".json" and p.with_suffix(".py").exists():
            err.append(f"{p.with_suffix('.py')}: a Python module of the same name (one of the two only)")
    d = json.loads(diz.read_text()) if diz.is_file() else {"formato": 1, "nota": "", "dizionario": {}, "voci_guida": {},
                                                            "allegati": {}, "salva": {}, "non_provabili": {}}
    gia = [k for k in (PAGINA, PERCORSO, ATTIVITA) if d.get("dizionario", {}).get(k)]
    if gia and not sovrascrivi:
        err.append(f"{diz}: entries for {', '.join(gia)} are there already (--sovrascrivi replaces them)")
    if err:
        raise Errore("\n".join(err))
    scritti = []
    for rel, testo in file.items():
        p = cartella / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(testo)
        scritti.append(p)
    gs = gruppi(doc)
    d.setdefault("dizionario", {}).update(voci_dizionario())
    salva = d.setdefault("salva", {})
    for k in [k for k in salva if k.split("#")[0] in (PAGINA, PERCORSO, ATTIVITA)]:
        del salva[k]
    salva.update(voci_salva(gs, breve_nel_banco(cartella)))
    diz.parent.mkdir(parents=True, exist_ok=True)
    diz.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n")
    scritti.append(diz)
    return scritti


def stampa_gruppi(doc, gs):
    per = {o["sigla"]: o for o in doc["obiettivi"]}
    for i, g in enumerate(gs, 1):
        print(f"percorso {i} «{g['titolo']}»: pairs {', '.join(map(str, g['coppie']))}")
        for s in g["obiettivi"] or g["copiati"]:
            print(f"  {s} ({per[s]['area']}; pairs {', '.join(map(str, per[s]['coppie']))})"
                  + (" copied" if g["copiati"] else ""))


def _opzione(argv, nome):
    if nome in argv:
        i = argv.index(nome)
        if i + 1 >= len(argv):
            sys.exit(f"{nome}: what?")
        return argv[i + 1]
    return None


def main(argv):
    if not argv or argv[0] not in ("gruppi", "scrivi"):
        sys.exit(__doc__)
    cartella = _opzione(argv, "--cartella")
    if cartella is None and (argv[0] == "scrivi" or "--rav" not in argv):
        scuola.richiedi()   # with no school found, the draft would land in the engine's own folder
    if cartella is not None and not (Path(cartella) / "scuola.json").is_file():
        # the school folder itself (scopri.py's --cartella is the folder that holds scuola/: not this)
        sys.exit(f"--cartella {cartella}: no scuola.json there; give the school folder (the one holding scuola.json)")
    rav_file = _opzione(argv, "--rav") or (str(Path(cartella) / "rav.json") if cartella else None)
    doc = R.carica(rav_file)
    if doc is None:
        sys.exit(f"manca: {rav_file or R.FILE} (the RAV as data: portale/rav_sintesi.py leggi)")
    try:
        if argv[0] == "gruppi":
            stampa_gruppi(prepara(doc), gruppi(doc))
            return
        n = _opzione(argv, "--esistenti")
        if n is not None and not n.isdigit():
            sys.exit("--esistenti: a number")
        esistenti = int(n) if n is not None else percorsi_sul_portale(cartella)
        for p in scrivi(doc, cartella or scuola.RADICE, esistenti, "--sovrascrivi" in argv, dichiarati=n is not None):
            print(f"written: {p}")
        stampa_gruppi(prepara(doc), gruppi(doc))
        if esistenti is None:
            print("percorsi on the portal: unknown (scelte-strategiche/04 not crawled yet): check before the run")
        print("next: read the guide with the school and rewrite it; then domande check, piano check, "
              "catalogo.py check --pagina 'scelte-strategiche/04*', coerenza.py (the ptof-stesura skill)")
    except Errore as e:
        print(e)
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
