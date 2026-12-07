#!/usr/bin/env python3
"""The fill plan: for every page Claude fills, which box gets which value, generated from the
guides, the dictionary and the head teacher's answers. impresa-in-un-minuto's gen.py, for the PTOF.

A page's recipe (one module per guide in this package, `PAGINE = [...]`) names each box by the
catalogue's identity (SIDI.identita: n, id, k, l, v, riga, mod, voce) and says where its value
comes from: a guide's text (Citazione, Codice, Cella), a fixed value, or an answer (Risposta). A
step can wait on an answer (`quando`, as in domande/). `genera()` resolves every text against the
answers (domande/: a bracket's marker says which question fills it) and **writes nothing** if any
step is unaccounted for:
    - a box the catalogue doesn't have (or a voce the page doesn't have, or of another tipo);
    - a text still holding a bracket after its answers, or a marker naming no question;
    - a text longer than its box's limit;
    - a page of the dictionary with `testo` / `spunta` / `sua` entries and no recipe (or no
      `NIENTE` saying why nothing is filled there).

The plan (JSON) is what compila.js reads, page by page: {chiave, apri, passi}. It holds school
facts (their answers): write it outside the repo (default ~/.cache/ptof-piano/), or run the
private-terms check (catalogo.private_terms) before committing one.

    python3 portale/piano genera RISPOSTE [--out FILE]   the plan; exit 1 and nothing written on a problem
    python3 portale/piano check [RISPOSTE]               the recipes against the catalogue, with every
                                                         question answered "Non so" (or with RISPOSTE)
    python3 portale/piano diff A.json B.json             what moved between two plans, page by page
    python3 portale/piano conta                          pages, steps, and every held item (TRATTENUTI)
"""
import hashlib
import importlib
import json
import pkgutil
import re
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
PORTALE = HERE.parent
sys.path.insert(0, str(PORTALE))
import scuola  # noqa: E402  (before dizionario: the school's)
scuola.richiedi()
SCUOLA = scuola.monta(sys.modules[__name__], "piano")   # the school's recipe modules join this package
import catalogo  # noqa: E402
import dizionario  # noqa: E402
import domande as dm  # noqa: E402

OUT = Path.home() / ".cache" / "ptof-piano" / "piano.json"


# ---------------------------------------------------------------- recipes

def Pagina(chiave, passi, apri=None, quando=None, nota="", record=None, nuovo=None, modale=False, chiusura=None,
           dopo=False):
    """One page (or one detail record) to fill. `chiave`: the catalogue key its boxes are checked
    against. `apri`: the SIDI calls that open it, in order (default: catalogo.PAGINE's), e.g.
    ["SIDI.go('curricolo/06')", "SIDI.open('attivita', 94)"]. `record`: for a record of a list,
    words its title must contain once opened (the run checks them before filling: an id that
    moved never fills the wrong record). `nuovo`: a new record (the list's Aggiungi, data-<attr>
    0), e.g. "percorso", or {data attrs}: the run opens it with the guard armed for exactly that.
    `modale`: the record is edited in the page's pop-up (opened in place, no new page): its boxes are
    filled and its own Salva pressed inside the pop-up only. `chiusura`: the publishing flow, last in
    the plan whatever the module order: "genera" (Genera PTOF: filled and saved like a page), then
    "pubblica" (the delibere's dates and numbers: filled, never saved; the run stops there and
    COMPILA.pubblica goes only after their «sì» in the chat). `dopo`: after every other page (before the
    schede), for a record that links a PdM percorso or a rete the run itself creates (CREATI)."""
    assert chiusura in (None,) + CHIUSURA, chiusura
    return {"chiave": chiave, "passi": passi, "apri": apri, "quando": _gate(quando), "nota": nota,
            "record": record, "nuovo": nuovo, "modale": modale, "chiusura": chiusura, "dopo": dopo}


CHIUSURA = ("genera", "pubblica")
# The plan the guides are written for, as the PTOF home says it. The run checks it there before any
# Salva (COMPILA.controllaPiano): the drift gate compares a page's form only, so another year's plan,
# or a plan already published, would pass it.
PTOF = {"triennio": "2025 - 2028", "anno": "2026/27"}


def _gate(q):
    if not q:
        return []
    return [q] if isinstance(q, tuple) else list(q)   # a Qualsiasi is a tuple too: one gate


def spunta(campo, valore=True, quando=None):
    return {"campo": campo, "fa": "spunta", "valore": valore, "quando": _gate(quando)}


def scegli(campo, valore, quando=None):
    return {"campo": campo, "fa": "scegli", "valore": valore, "quando": _gate(quando)}


def testo(campo, valore, quando=None):
    return {"campo": campo, "fa": "testo", "valore": valore, "quando": _gate(quando)}


def html(campo, valore, quando=None):
    return {"campo": campo, "fa": "html", "valore": valore, "quando": _gate(quando)}


def aggiungi(campo, valore, quando=None):
    """Add `valore` at the end of the box's present text, nothing replaced (compila.js: skipped when
    the text already holds it, so a second run adds nothing)."""
    return {"campo": campo, "fa": "aggiungi", "valore": valore, "quando": _gate(quando)}


def cambia(campo, da, valore, quando=None):
    """Replace the words `da` in the box's present text with `valore` (a year, a name); done when
    the text holds `valore` and no longer `da`."""
    return {"campo": campo, "fa": "sostituisci", "da": da, "valore": valore, "quando": _gate(quando)}


def voce(chiave, spunta=True, stato=None, approfondimento=None, quando=None):
    """A checklist voce: its tick, Stato (A) and Approfondimento (A, B). `spunta` may itself be an
    answer (Risposta / Se), so "spunta solo se vero" is one step."""
    return {"voce": chiave, "fa": "voce", "spunta": spunta, "stato": stato, "approfondimento": approfondimento,
            "quando": _gate(quando)}


# ---------------------------------------------------------------- the scheda attività
# A new record under a Lista attività voce (Benessere, Territorio, Inclusione, Continuità,
# Internazionalizzazione). One form under every voce, read on the portal on 6 December 2026 (a new
# scheda of Progetti Erasmus+ ed eTwinning, left unsaved: catalogue key SCHEDA, offline copy in the
# bench). Its boxes are named as on that form; each scheda's steps are checked against it, and the
# run's drift gate compares the opened scheda with it (the entry's `forma` and `impronta`).

SCHEDA = "curricolo/scheda-attivita"
# A list's blank form (its «Aggiungi»), stored as <key>#nuovo: what a `nuovo` page is checked against
NUOVO = "#nuovo"
# A new record, found again once saved (the read-back on a fresh load, a resumed run): its list shows
# it as a row whose first cell is its title, with a pencil that SIDI.open opens. Per kind of `nuovo`
# (the list's Aggiungi): the box whose value is that title, and that pencil (a data attribute, or a
# class; `dati`: data attributes the pencil must carry, a funzionigramma row's group). Read on the
# offline copies of the six lists, 6 December 2026. COMPILA.apriNuovo(nuovo, ritrova) opens the saved
# one when the list has it: never a second record with the same title.
# A record the school already has (an Ampliamento initiative, a PNRR project), opened from its list by
# the title in its row's first cell: `apri` [list, {"esistente": link, "titolo": "…"}], resolved to
# COMPILA.apriNuovo(link, {link, titolo}, {soloEsistente: true}) (a missing or doubled title stops the
# run), never by an id read on another school's portal.
ESISTENTI = {"attivita": "curricolo/06", "prg": "scelte-strategiche/07"}
RITROVA = {
    ".btn-add-pfpd": ("titolo", ".btn-dettaglio-pfpd"),                   # formazione docenti
    "prgpercorso": ("titoloPercorso", "prgpercorso"),                    # PdM percorso
    "prgattivita": ("titoloAttivita", "prgattivita"),                    # PdM attività, in its percorso
    "progrete": ("desTitoloRete", "progrete"),                           # rete / convenzione
    ".btn-add-servizio-offerto": ("selectedVal", ".btn-detail-servizio-offerto"),   # Organizzazione Uffici
    "cod": ("desRuo", ".btn-detail-riga-fzg"),                           # funzionigramma, {cod, prg: 0}
}


def ritrova_di(nuovo, passi):
    """The entry's `ritrova` ({link, titolo[, dati]}), from its kind of `nuovo` and the value its title
    box gets; raises Problema if the kind is unknown or the plan gives it no title."""
    kind = "cod" if isinstance(nuovo, dict) and "cod" in nuovo else nuovo if isinstance(nuovo, str) else None
    if kind not in RITROVA:
        raise Problema(f"a new record ({nuovo}) with no way to find it again once saved (piano RITROVA)")
    box, link = RITROVA[kind]
    titolo = next((p.get("valore") for p in passi if p.get("campo", {}).get("n") == box), None)
    if not isinstance(titolo, str) or not titolo.strip():
        raise Problema(f"a new record with no title: no step fills {box}, which its list shows")
    out = {"link": link, "titolo": " ".join(titolo.split())}
    if kind == "cod":
        out["dati"] = {"cod": nuovo["cod"]}
    return out
OBIETTIVI_N = "listaObiettiviFormativi[].checked"
COPPIA_N = "prioritaStrategiche.aree[].rows[].checked"
FONDI = ["Fondo FIS", "PON", "PNRR", "Agenda SUD", "Agenda Nord", "Piano estate", "Altro"]
# A PdM percorso the plan itself creates (piano_di_miglioramento PERCORSO_3), and the answer that
# creates it: on the scheda only once it is saved, so the tick is gated on that answer, the schede
# come after every page (genera), and the rehearsal can't try it on the copy (`creato`).
PERCORSI_NUOVI = {k: tuple(v) for k, v in scuola.fatti().get("percorsi_nuovi", {}).items()}   # scuola.json
# A rete the plan itself creates (reti_convenzioni, Passo 4: its Denominazione), and the answer that
# creates it: the same for a record that ticks it (Ampliamento #17). test_piano holds the name to the guide.
RETI_NUOVE = {k: tuple(v) for k, v in scuola.fatti().get("reti_nuove", {}).items()}   # scuola.json
# The box that links a record to what the run creates, by its label: which of the two above it names
CREATI = {"percorsiCollegati": PERCORSI_NUOVI, "retiCollegate": RETI_NUOVE}


def creato(campo, nome, quando=None):
    """A step that ticks, by its label, a PdM percorso or a rete the plan creates: gated on the answer
    that creates it, marked `creato` (not on the crawled page: generation checks the name against
    CREATI instead; the rehearsal leaves it out on the copy), and its page must be `dopo`."""
    gate = {**PERCORSI_NUOVI, **RETI_NUOVE}[nome]
    return dict(spunta(dict(campo, l=nome), quando=[gate] + _gate(quando)), creato=nome)
# the RAV's pairs, as Ampliamento, the PdM and the scheda number them: the school's rav.json (rav.py); a
# school with none has none, and a recipe that ticks a pair is refused until the RAV is read
import rav  # noqa: E402
COPPIE = set(rav.coppie(rav.carica() or {}))


def Scheda(pagina, voce, titolo, classe, destinatari, descrizione, risultati, obiettivi=(), coppie=(),
           pdm=None, fondi=(), fondo_altro=None, rete=None, materiali=None, professionali=None,
           quando=None, nota=""):
    """One activity of a Lista attività voce. Values may be Valore (Citazione, Risposta…).
    `obiettivi`: each obiettivo formativo's first words; `coppie`: RAV pair numbers; `rete`: words of
    the rete's name as Reti e Convenzioni lists it (None: No); `pdm`: a PdM percorso's name; `fondi`:
    of FONDI («Altro» with `fondo_altro`, the fondo's name)."""
    P = [testo({"n": "titolo"}, titolo), testo({"n": "classe"}, classe), testo({"n": "destinatari"}, destinatari),
         html({"n": "summernoteDescrizione"}, descrizione)]
    P += [spunta({"n": OBIETTIVI_N, "riga~": o}) for o in obiettivi]
    P += [spunta({"n": COPPIA_N, "coppia": c}) for c in coppie]
    P.append(html({"n": "summernoteRisultati"}, risultati))
    if materiali:
        P.append(testo({"n": "risorseMateriali"}, materiali))
    if professionali:
        P.append(testo({"n": "risorseProfessionali"}, professionali))
    if rete:   # words of a name, or an answer that gives them (None: no rete, the radio stays on No)
        P.append(dict(scegli({"n": "flagSvoltaInRete", "v": "S"}, "Sì"), se=rete))
        P.append(spunta({"n": "retiCollegate", "l~": rete}))
    if pdm:
        gate = PERCORSI_NUOVI.get(pdm)
        creato = {"creato": "PdM percorso " + pdm} if gate else {}   # both steps: Sì alone is refused
        P.append(dict(scegli({"n": "flagCollegataPdm", "v": "S"}, "Sì", quando=gate), **creato))
        P.append(dict(spunta({"n": "percorsiCollegati", "l": pdm}, quando=gate), **creato))
    for f in fondi:
        P.append(spunta({"n": "fondiScelti", "v": "999"} if f == "Altro" else {"n": "fondiScelti", "l": f}))
    if fondo_altro:
        P.append(testo({"n": "desAltroFondi[]"}, fondo_altro))
    return {"chiave": pagina, "scheda": voce, "titolo": titolo if isinstance(titolo, str) else repr(titolo),
            "passi": P, "apri": None, "quando": _gate(quando), "nota": nota}


def riga_di(rec, n, parole):
    """The one row of a grid field whose text holds these words (folded): its exact text."""
    f = next((f for f in rec.get("campi", []) if f.get("n") == n), {})
    hits = [r for r in f.get("righe") or [] if dizionario.fold(parole) in dizionario.fold(r)]
    if len(hits) != 1:
        raise Problema(f"{len(hits)} rows of {n} hold «{parole}»")
    return hits[0]


def controlla_scheda(key, rec, r, scheda):
    """Problems of one scheda: its voce on the page, the required boxes, every step on the scheda's form."""
    out = []
    v = next((x for x in rec.get("voci", []) if x["k"] == r["scheda"]), None)
    if v is None:
        return [f"no voce {r['scheda']} on the page"]
    if not v.get("lista"):
        out.append(f"voce {r['scheda']} has no Lista attività")
    obb = {"titolo": 0, "classe": 0, "summernoteDescrizione": 0, "summernoteRisultati": 0}
    nomi = {"titolo": "Titolo attività", "classe": "Classe", "summernoteDescrizione": "Descrizione sintetica",
            "summernoteRisultati": "Risultati attesi"}
    for p in r["passi"]:
        n = p["campo"].get("n")
        if n in obb and str(p.get("valore") or "").strip():
            obb[n] += 1
        if p.get("creato") and p["campo"].get("n") in CREATI:
            out += controlla_creato(p)
            continue
        out += controlla_passo(SCHEDA, scheda, p)
    out += [f"required «{nomi[k]}» empty" for k, n in obb.items() if not n]
    return out


def controlla_creato(p, quando=None):
    """A `creato` step's box: one of CREATI's. Its name is scuola.json's (percorsi_nuovi, reti_nuove), and
    then the step or its page (`quando`: their gates together) carries the answer that creates it, as
    creato() adds it; or it is a record the plan itself creates, held once the plan is whole (creati_errori)."""
    nuovi = CREATI.get(p["campo"].get("n"))
    if nuovi is None:
        return [f"{p['creato']}: {p['campo'].get('n')} links nothing the plan creates"]
    nome = p["campo"].get("l")
    if nome in nuovi and quando is not None:
        porta = json.dumps(list(nuovi[nome]), ensure_ascii=False)
        if porta not in {json.dumps(list(g), ensure_ascii=False) for g in quando if isinstance(g, (list, tuple))}:
            return [f"{p['creato']}: links «{nome}» with no gate {porta}, the answer that creates it (scuola.json)"]
    return []


# CREATI's boxes, and the kind of new record that creates what each links (piano RITROVA's)
CREA = {"percorsiCollegati": "prgpercorso", "retiCollegate": "progrete"}


def creati_errori(out):
    """Every `creato` step names scuola.json's percorso or rete, or one a page of this plan creates (its
    `ritrova` title): a step whose record these answers don't create must carry its creator's gates."""
    fatti = {n: {dizionario.fold(e["ritrova"]["titolo"]) for e in out if e.get("nuovo") == k and e.get("ritrova")}
             for n, k in CREA.items()}
    problemi = []
    for e in out:
        for p in e.get("passi", []):
            n = p.get("campo", {}).get("n")
            if not p.get("creato") or n not in CREATI:
                continue
            nome = p["campo"].get("l")
            if nome in CREATI[n] or dizionario.fold(str(nome)) in fatti[n]:
                continue
            problemi.append(f"{e['chiave']}: links «{nome}», which these answers don't create (scuola.json, or a page "
                            f"with nuovo {CREA[n]} and that title): gate the step on its creator's answers")
    return problemi


def rimuovi(riga, motivo, quando=None):
    """The one deletion the rules allow: a row the plan itself names (CLAUDE.md: «a row the plan
    itself removes, such as an old PdM obiettivo»). `riga`: words of the row's text, which must
    name exactly one row of the page's list; `motivo`: why, in the guide's words. Only on
    scelte-strategiche/04/percorso (generation refuses it elsewhere)."""
    return {"riga": riga, "fa": "rimuovi", "motivo": motivo, "quando": _gate(quando)}


RIMUOVE = {"scelte-strategiche/04/percorso"}   # the pages where the plan may remove a row


# The RAV's process areas as the PdM percorso lists them (#collapse-<code>, data-codarearav; the
# page and its blank form both have these seven, mappa-sidi.md «Dettaglio percorso»)
AREE_RAV = {
    "Curricolo, progettazione e valutazione": "31",
    "Ambiente di apprendimento": "32",
    "Inclusione e differenziazione": "33",
    "Continuità e orientamento": "34",
    "Orientamento strategico e organizzazione della scuola": "35",
    "Sviluppo e valorizzazione delle risorse umane": "36",
    "Integrazione con il territorio e rapporti con le famiglie": "37",
}
AGGIUNGE = {"scelte-strategiche/04/percorso"}   # the pages where the plan adds an obiettivo di processo


def obiettivo(fonte, inizio, quando=None):
    """A new obiettivo di processo on a PdM percorso: the row of the guide's table «| Area | Obiettivo
    (testo del RAV) | …» whose obiettivo starts with `inizio`. The run adds it with the area's
    «Aggiungi nuovo obiettivo di processo» (compila.js), or ticks it if the RAV's own box is there,
    or does nothing if it is already linked. Never «Importa obiettivi dal RAV»."""
    return {"fa": "obiettivo", "area": RigaRav(fonte, inizio, "area"), "valore": RigaRav(fonte, inizio, "testo"),
            "quando": _gate(quando)}


NIENTE = "niente"   # a page module's `NIENTE = {key: why}`: pages of the dictionary not filled, and why


# ---------------------------------------------------------------- held

# What a guide asks for and the plan does not fill: impresa-in-un-minuto's refusals marked
# `unmapped: true`, which its coverage.md counts as Level 2. Each page module lists its own in
# `TRATTENUTI = [Trattenuto(...)]`; `trattenuti()` gathers them, the scoreboard (catalogo.py count)
# counts and lists them, and `trattenuti_errori()` holds them to the catalogue (piano check,
# catalogo.py check). A module's docstring may say more; the list is what counts.
TIPI = {
    "mappa": "the map can't fill it yet: a box the catalogue can't name, or a record the run creates first",
    "assistenza": "the maintainer's call: an import, an upload, a deletion, or a value the guide can't fix",
    "portale": "the portal refuses it as the page stands",
}


def Trattenuto(chiave, cosa, perche, tipo, quanti=1):
    """One thing the plan holds back. `chiave`: the page (catalogo.PAGINE); `cosa`: what the guide asks,
    in a line; `perche`: why the plan can't; `tipo`: a key of TIPI; `quanti`: how many boxes, rows or
    records it stands for."""
    return {"chiave": chiave, "cosa": cosa, "perche": perche, "tipo": tipo, "quanti": quanti}


def trattenuti():
    """Every module's TRATTENUTI, in module order, each with its module."""
    out = []
    for name, mod in moduli():
        out += [dict(t, modulo=name) for t in getattr(mod, "TRATTENUTI", [])]
    return out


def trattenuti_errori(lista=None):
    """A held item on no page of the catalogue, of no known kind, without its what or why, or twice."""
    pagine = {k for k, _, _ in catalogo.PAGINE}
    out, visti = [], set()
    for t in trattenuti() if lista is None else lista:
        if not isinstance(t, dict):
            out.append(f"held {t!r}: not a Trattenuto(...)")
            continue
        where = f"{t.get('modulo', '?')}: held «{t.get('cosa')}»"
        if set(t) - {"modulo"} != {"chiave", "cosa", "perche", "tipo", "quanti"}:
            out.append(f"{where}: not a Trattenuto(...)")
            continue
        if t["chiave"] not in pagine:
            out.append(f"{where}: {t['chiave']} is no page of the catalogue")
        if t["tipo"] not in TIPI:
            out.append(f"{where}: kind «{t['tipo']}» is none of {', '.join(TIPI)}")
        if not str(t["cosa"]).strip() or not str(t["perche"]).strip():
            out.append(f"{where}: says neither what nor why")
        if not isinstance(t["quanti"], int) or t["quanti"] < 1:
            out.append(f"{where}: quanti must be 1 or more")
        k = (t["chiave"], t["cosa"])
        if k in visti:
            out.append(f"{where}: listed twice")
        visti.add(k)
    return out


# ---------------------------------------------------------------- values

class Valore:
    def valuta(self, ctx):
        raise NotImplementedError


class Citazione(Valore):
    """The n-th blockquote (0-based) of a guide section, optionally the first after a line
    containing `dopo`. As HTML: one <p> per paragraph of the quote."""
    def __init__(self, fonte, n=0, dopo=None, html=True):
        self.fonte, self.n, self.dopo, self.html = fonte, n, dopo, html

    def valuta(self, ctx):
        sec = sezione(self.fonte)
        if self.dopo:
            i = sec.find(self.dopo)
            if i < 0:
                raise Problema(f"{self.fonte}: no «{self.dopo}» in the section")
            sec = sec[i:]
        qs = citazioni(sec)
        if self.n >= len(qs):
            raise Problema(f"{self.fonte}: no quote #{self.n}" + (f" after «{self.dopo}»" if self.dopo else ""))
        paras = [risolvi(p, ctx) for p in qs[self.n]]
        return "".join(f"<p>{p}</p>" for p in paras if p) if self.html else "\n".join(p for p in paras if p)

    def __repr__(self):
        return f"Citazione({self.fonte!r}, {self.n}{', dopo=' + repr(self.dopo) if self.dopo else ''})"


class Codice(Valore):
    """The n-th `backticked` text of a guide section (after `dopo`), resolved."""
    def __init__(self, fonte, n=0, dopo=None):
        self.fonte, self.n, self.dopo = fonte, n, dopo

    def valuta(self, ctx):
        sec = sezione(self.fonte)
        if self.dopo:
            i = sec.find(self.dopo)
            if i < 0:
                raise Problema(f"{self.fonte}: no «{self.dopo}» in the section")
            sec = sec[i:]
        found = re.findall(r"`([^`]+)`", sec)
        if self.n >= len(found):
            raise Problema(f"{self.fonte}: no code text #{self.n}")
        return risolvi(" ".join(found[self.n].split()), ctx)

    def __repr__(self):
        return f"Codice({self.fonte!r}, {self.n})"


class Cella(Valore):
    """A table cell of a guide section: the row whose first cell starts with `riga`, column `col`
    (1 = the second cell). Backticks and bold are dropped; a cell that is a quote (> …) is its text."""
    def __init__(self, fonte, riga, col=1):
        self.fonte, self.riga, self.col = fonte, riga, col

    def valuta(self, ctx):
        for line in sezione(self.fonte).splitlines():
            if not line.startswith("|"):
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if cells and dizionario.fold(cells[0].replace("`", "")).startswith(dizionario.fold(self.riga)) and len(cells) > self.col:
                c = cells[self.col].replace("**", "")
                c = re.sub(r"^>\s*", "", c)
                c = c.replace("`", "")
                return risolvi(c, ctx)
        raise Problema(f"{self.fonte}: no table row «{self.riga}»")

    def __repr__(self):
        return f"Cella({self.fonte!r}, {self.riga!r}, {self.col})"


class RigaRav(Valore):
    """A row of a guide's obiettivi table (| Area | Obiettivo (testo del RAV) | …): the one whose
    obiettivo starts with `inizio`. parte «testo»: the obiettivo as the guide quotes it; «area»: its
    RAV area's code (AREE_RAV)."""
    def __init__(self, fonte, inizio, parte):
        self.fonte, self.inizio, self.parte = fonte, inizio, parte

    def valuta(self, ctx):
        righe = []
        for line in sezione(self.fonte).splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.startswith("|") else []
            if len(cells) > 1 and dizionario.fold(cells[1]).startswith(dizionario.fold(self.inizio)):
                righe.append(cells)
        if len(righe) != 1:
            raise Problema(f"{self.fonte}: {len(righe)} obiettivi table rows start «{self.inizio}»")
        area, testo = righe[0][0], righe[0][1].replace("**", "").replace("`", "")
        if self.parte == "testo":
            return testo
        if area not in AREE_RAV:
            raise Problema(f"{self.fonte}: «{area}» is not a RAV area of the percorso (AREE_RAV)")
        return AREE_RAV[area]

    def __repr__(self):
        return f"RigaRav({self.fonte!r}, {self.inizio!r}, {self.parte!r})"


class Risposta(Valore):
    """Their answer to a question, through `mappa` (answer -> value; a missing key is a problem)."""
    def __init__(self, qid, mappa=None):
        self.qid, self.mappa = qid, mappa

    def valuta(self, ctx):
        a = ctx.risposta(self.qid)
        if self.mappa is None:
            return a
        if a not in self.mappa:
            raise Problema(f"answer «{a}» to {self.qid} has no value in the recipe")
        return self.mappa[a]


class Data(Valore):
    """A date the user gave, as the portal's datepickers want it (gg/mm/aaaa): domande.data_di, which
    `rispondi` already applied to a question with forma DATA. Checked again here: a day may have
    been answered before it passed. Empty stays empty."""
    def __init__(self, v):
        self.v = v

    def valuta(self, ctx):
        a = (valuta(self.v, ctx) or "").strip()
        if not a:
            return a
        try:
            return dm.data_di(a)
        except ValueError as e:
            raise Problema(str(e)) from None


class Testo(Valore):
    """Text made of parts: strings and values, joined."""
    def __init__(self, *parti):
        self.parti = parti

    def valuta(self, ctx):
        return pulisci("".join(str(valuta(p, ctx)) for p in self.parti))


class Paragrafi(Valore):
    """HTML: one <p> per part (a string or a value); an empty part is dropped."""
    def __init__(self, *parti):
        self.parti = parti

    def valuta(self, ctx):
        out = []
        for p in self.parti:
            v = valuta(p, ctx)
            v = re.sub(r"^<p>|</p>$", "", v) if isinstance(v, str) else v
            if v:
                out.append(v if v.startswith("<p>") else f"<p>{v}</p>")
        return "".join(out)


def Qualsiasi(*gates):
    """A gate that holds when any of its (id, answer) holds."""
    return ("qualsiasi", gates)


def Se(qid, si, no):
    """A SI_NO answer: `si` when Sì, `no` otherwise (No, Non so, not asked)."""
    return Risposta(qid, {dm.SI: si, dm.NO: no, "": no})


# ---------------------------------------------------------------- guide texts

class Problema(Exception):
    pass


def sezione(fonte):
    """The raw section (markers kept: they say which question fills each bracket)."""
    p = dizionario.resolve(fonte)
    if not p:
        raise Problema(f"{fonte}: no such file")
    text = p.read_text()
    if "#" not in fonte:
        return text
    want = dizionario.fold(fonte.split("#", 1)[1])
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"(#+)\s", line)
        if m and want in dizionario.fold(dm.MARCA.sub("", line)):
            level, out = len(m.group(1)), [line]
            for nxt in lines[i + 1:]:
                n = re.match(r"(#+)\s", nxt)
                if n and len(n.group(1)) <= level:
                    break
                out.append(nxt)
            return "\n".join(out)
    raise Problema(f"{fonte}: no such heading")


def citazioni(text):
    """The blockquotes of a text, each as a list of its paragraphs (a `>` line alone ends one)."""
    out, cur, para = [], [], []
    for line in text.splitlines() + [""]:
        s = line.strip()
        if s.startswith(">"):
            body = s[1:].strip()
            if body:
                para.append(body)
            elif para:
                cur.append(" ".join(para))
                para = []
        else:
            if para:
                cur.append(" ".join(para))
                para = []
            if cur:
                out.append(cur)
                cur = []
    return out


GAP = re.compile(r"\[(?!\s?\]|x\])([^\[\]]+)\]((?:[*_`])*)<!--q:([^>]*?)-->", re.S)


class Ctx:
    """The answers, with the questions' gates and "Non so" applied."""
    def __init__(self, risposte):
        self.qs = {q["id"]: q for q in dm.tutte()}
        self.risposte = dict(risposte)
        self.usate = set()

    def risposta(self, qid):
        q = self.qs.get(qid)
        if q is None:
            raise Problema(f"no question «{qid}»")
        self.usate.add(qid)
        if not dm.da_chiedere(q, self.risposte, self.qs) and q["quando"]:
            return q["non_so"]
        return dm.vale(q, self.risposte)[0]

    def vale(self, gates):
        """Do the gates hold? [("id", "Sì"), ("id", ("a", "b")), Qualsiasi(("id", "Sì"), …)]"""
        for qid, want in gates:
            if qid == "qualsiasi":
                if not any(self.vale([g]) for g in want):
                    return False
                continue
            a = self.risposta(qid)
            if a not in (want if isinstance(want, tuple) else (want,)):
                return False
        return True


def sostituisci(inner, q, a):
    """What one answer puts in place of the bracket `inner`."""
    if a == "":
        return ""
    if q["tipo"] == dm.SI_NO:
        return inner if a == dm.SI else ""
    if q["tipo"] == dm.SCELTA:
        return a
    # TESTO: a lead-in with an ellipsis («Attività: …», «con laboratori su …») keeps its words;
    # a list of examples («a / b / …») or a bare placeholder is replaced whole.
    if ("…" in inner or "..." in inner) and "/" not in inner:
        return re.sub(r"…|\.\.\.", lambda _m: a, inner, count=1)
    return a


def risolvi(text, ctx):
    """A guide text with every bracket answered and every marker gone. Raises Problema if a bracket
    stays (no marker, a not-a-fact marker, a question that names nothing)."""
    def one(m):
        inner, chiuse = m.group(1), m.group(2)
        ids = [x.strip() for x in m.group(3).split(",") if x.strip()]
        if not ids:
            raise Problema(f"a bracket marked as not a fact inside a text to write: «[{inner[:60]}]»")
        out = inner
        for qid in ids:
            q = ctx.qs.get(qid)
            if q is None:
                raise Problema(f"marker names «{qid}», no such question")
            out = sostituisci(out, q, ctx.risposta(qid))
            if out == "":
                break
        return out + chiuse if out else ""
    text = GAP.sub(one, text)
    text = dm.MARCA.sub("", text)
    left = dm.PARENTESI.search(text)
    if left:
        raise Problema(f"a bracket with no answer: «[{left.group(1)[:60]}]»")
    return pulisci(text)


def pulisci(s):
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r" +([,.;:)])", r"\1", s)
    s = re.sub(r"\( +", "(", s)
    s = re.sub(r",\s*([.;])", r"\1", s)
    s = re.sub(r"\(\s*\)", "", s)
    return s.strip()


# ---------------------------------------------------------------- the catalogue

# Keys that place a box rather than name it (compila.js combacia): a RAV pair's tick ('coppia'), the
# box beside hidden inputs ('accanto': "suffix=value", several joined by &), the box in a form whose action has these
# words ('f~'). The catalogue doesn't hold them; the rehearsal on the offline copy does.
DOVE = ("coppia", "accanto", "f~")


def combacia(campo, f, generica=False):
    """Does a catalogue field match a step's campo? A merged row (righe) matches its riga. `generica`:
    the page is the portal's generic structure (no school's rows yet)."""
    for k, want in campo.items():
        if k in DOVE:   # where the box sits on the page: the run checks it (compila.js), not the catalogue
            continue
        if k in ("g~", "l~"):   # the group heading above the box, or its label, contains these words
            if dizionario.fold(str(want)) not in dizionario.fold(str(f.get("g" if k == "g~" else "l") or "")):
                return False
            continue
        if k == "riga":
            if generica and f.get("n") in catalogo.RIGHE_DATI and not f.get("righe") and not f.get("riga"):
                continue   # the school's own rows, not on the generic structure: the run finds the row
            if want != f.get("riga") and want not in (f.get("righe") or []):
                return False
        elif str(f.get(k, "")) != str(want):
            return False
    return True


def limite_di(f):
    return dizionario.limite(f)


def _parole(s):
    return re.sub(r"[^a-z0-9]", "", dizionario.fold(s))


def controlla_obiettivi(passi):
    """A page's new obiettivi: no two the same (compila.js matches by letters and digits), none the
    words of a row the page removes (its rimuovi would find two rows, or read the new one back)."""
    out, visti = [], set()
    via = [_parole(p["riga"]) for p in passi if p["fa"] == "rimuovi"]
    for p in passi:
        if p["fa"] != "obiettivo":
            continue
        k = _parole(p["valore"])
        if k in visti:
            out.append(f"obiettivo «{p['valore'][:50]}» twice")
        visti.add(k)
        out += [f"obiettivo «{p['valore'][:50]}» holds the words of a row the page removes" for r in via if r and r in k]
    return out


def controlla_passo(key, rec, p):
    """Problems of one resolved step against the stored page."""
    out = []
    if p["fa"] == "rimuovi":
        return [] if key.split("#")[0] in RIMUOVE else [f"rimuovi on {key}: the plan removes rows only on {', '.join(sorted(RIMUOVE))}"]
    if p["fa"] == "obiettivo":
        if key.split("#")[0] not in AGGIUNGE:
            return [f"obiettivo on {key}: the plan adds obiettivi only on {', '.join(sorted(AGGIUNGE))}"]
        if p.get("area") not in AREE_RAV.values():
            return [f"obiettivo «{str(p.get('valore'))[:40]}»: no RAV area {p.get('area')}"]
        if not str(p.get("valore") or "").strip():
            return ["obiettivo with no text"]
        if not any("nuovo obiettivo di processo" in (a.get("t") or "") for a in rec.get("azioni", [])):
            return [f"obiettivo: {key} has no «Aggiungi nuovo obiettivo di processo»"]
        return []
    if p["fa"] == "voce":
        v = next((x for x in rec.get("voci", []) if x["k"] == p["voce"]), None)
        if v is None:
            return [f"no voce {p['voce']} on the page"]
        tipo = v.get("tipo", "")
        if p.get("stato") and "A" not in tipo:
            out.append(f"voce {p['voce']} (tipo {tipo}) has no Stato")
        if p.get("approfondimento") and not ({"A", "B"} & set(tipo)):
            out.append(f"voce {p['voce']} (tipo {tipo}) has no Approfondimento")
        if p.get("spunta") and "A" in tipo and not v.get("on") and not p.get("stato"):
            out.append(f"voce {p['voce']} ticked with no Stato: the page's Salva refuses it")
        return out
    n = p["campo"].get("n", "")
    if n.startswith("alt_"):   # a voce's Altro «Specificare»: disabled until the tick, so not crawled as a field
        v = next((x for x in rec.get("voci", []) if x["k"] == n[4:]), None)
        if v is None or "alt" not in (v.get("max") or {}):
            return [f"no Altro voce {n[4:]} with a Specificare box"]
        if len(str(p["valore"])) > v["max"]["alt"]:
            out.append(f"{n}: {len(p['valore'])} characters, the box holds {v['max']['alt']}")
        return out
    c = p["campo"]
    if "coppia" in c and c["coppia"] not in COPPIE:
        out.append(f"coppia {c['coppia']}: not a pair of the RAV ({', '.join(map(str, sorted(COPPIE)))})")
    if "accanto" in c and not re.fullmatch(r"[\w.]+=[^=&]+(&[\w.]+=[^=&]+)*", str(c["accanto"])):
        out.append(f"accanto {c['accanto']!r}: write it as suffix=value, several joined by &")
    generica = rec.get("origine") == "struttura"
    hits = [f for f in rec.get("campi", []) if combacia(p["campo"], f, generica)]
    if not hits:
        return [f"no box {json.dumps(p['campo'], ensure_ascii=False)} on the page"]
    if "l~" in c and len(hits) > 1:
        return [f"{len(hits)} boxes {json.dumps(p['campo'], ensure_ascii=False)} on the page: name one"]
    f = hits[0]
    lim = limite_di(f)
    if p["fa"] == "aggiungi" and isinstance(p["valore"], str) and lim and f.get("len") is not None:
        if f["len"] + 2 + len(p["valore"]) > lim:
            out.append(f"{json.dumps(p['campo'], ensure_ascii=False)}: {f['len']} characters today + "
                       f"{len(p['valore'])} added, the box holds {lim}")
    if p["fa"] == "sostituisci" and not p.get("da"):
        out.append(f"{json.dumps(p['campo'], ensure_ascii=False)}: sostituisci with no words to replace")
    if p["fa"] in ("testo", "html") and isinstance(p["valore"], str) and lim:
        n = len(dizionario.MARCA.sub("", re.sub(r"<[^>]+>", "", p["valore"]))) if p["fa"] == "html" else len(p["valore"])
        if n > lim:
            out.append(f"{json.dumps(p['campo'], ensure_ascii=False)}: {n} characters, the box holds {lim}")
    if p["fa"] == "scegli" and f.get("k") == "select" and f.get("opt"):
        if dizionario.fold(str(p["valore"])) not in {dizionario.fold(o) for o in f["opt"]}:
            out.append(f"{json.dumps(p['campo'], ensure_ascii=False)}: no option «{p['valore']}» ({' | '.join(f['opt'])})")
    return out


# ---------------------------------------------------------------- generation

MOTORE = ("__main__", "formato")   # the engine's own modules in this package: no recipes


def moduli():
    """[(name, module)] for the school's recipes, in name order: its Python modules and its data
    files (`<name>.json`, piano/formato.py). One name, one recipe: a module and a data file of the same
    name is an error."""
    out = {}
    for m in pkgutil.iter_modules([SCUOLA]):
        if m.name.startswith("test") or m.name in MOTORE:
            continue
        out[m.name] = importlib.import_module(f"piano.{m.name}")
    from piano import formato
    for f in sorted(Path(SCUOLA).glob("*.json")):
        if f.stem in out:
            raise SystemExit(f"piano: {f.stem}.py and {f.name} are both recipes for one name: keep one")
        out[f.stem] = formato.Modulo(f)
    return sorted(out.items())


def ricette():
    """Every page recipe, in module order, and every module's NIENTE."""
    pagine, niente = [], {}
    for name, mod in moduli():
        for p in getattr(mod, "PAGINE", []):
            pagine.append(dict(p, modulo=name, file=mod.path.name if hasattr(mod, "path") else f"{name}.py"))
        niente.update(getattr(mod, "NIENTE", {}))
    return pagine, niente


def valuta(v, ctx):
    return v.valuta(ctx) if isinstance(v, Valore) else v


def genera(risposte, solo=None):
    """(plan, problems). The plan only when there are none. `solo`: only those page keys (a
    partial plan, for a rehearsal: coverage is then checked for those pages alone)."""
    ctx = Ctx(risposte)
    recs = catalogo.stored()
    pagine, niente = ricette()
    if solo:
        pagine = [p for p in pagine if p["chiave"] in solo]
    problemi, out = list(dm.risposte_errori(risposte)), []   # answers as `domande rispondi` records them
    for pg in pagine:
        key = pg["chiave"]
        where = f"piano/{pg.get('file') or pg['modulo'] + '.py'} {key}"
        rec = recs.get(key)
        if pg.get("scheda"):
            where += f" scheda «{pg['titolo']}»"
        if rec is None:
            problemi.append(f"{where}: not a stored catalogue page")
            continue
        if pg.get("nuovo") and not pg.get("modale"):
            # a new record: its steps and the drift gate go by the blank form read on the portal
            # (catalogo NUOVI), not by a saved record, which can show more (the PdM percorso does)
            rec = recs.get(key + NUOVO)
            if rec is None:
                problemi.append(f"{where}: a new record, and its blank form {key}{NUOVO} is not in the catalogue "
                                "(catalogo.py NUOVI)")
                continue
        try:
            if not ctx.vale(pg["quando"]):
                continue
        except Problema as e:
            problemi.append(f"{where}: {e}")
            continue
        passi = []
        for i, p in enumerate(pg["passi"]):
            try:
                if not ctx.vale(p.get("quando") or []):
                    continue
                if "se" in p and not valuta(p["se"], ctx):
                    continue   # its condition (an answer) is empty
                r = {k: v for k, v in p.items() if k not in ("quando", "se")}
                if "campo" in r:
                    r["campo"] = {k: valuta(v, ctx) for k, v in r["campo"].items()}
                    if any(v in (None, "") for v in r["campo"].values()):
                        continue   # named by an answer that names nothing
                for k in ("valore", "da", "spunta", "stato", "approfondimento", "area"):
                    if k in r:
                        r[k] = valuta(r[k], ctx)
                if r["fa"] == "voce" and r["spunta"] in (dm.SI, dm.NO, ""):
                    r["spunta"] = r["spunta"] == dm.SI
                if r["fa"] == "voce" and r["spunta"] is False and not _gia_spuntata(rec, r["voce"]):
                    continue   # an unticked voce left unticked: nothing to do
            except Problema as e:
                problemi.append(f"{where} step {i}: {e}")
                continue
            if pg.get("scheda") and "riga~" in r.get("campo", {}):   # an obiettivo by its words: its exact row
                try:
                    c = dict(r["campo"])
                    c["riga"] = riga_di(recs.get(SCHEDA) or {}, c["n"], c.pop("riga~"))
                    r["campo"] = c
                except Problema as e:
                    problemi.append(f"{where} step {i}: {e}")
                    continue
            if not pg.get("scheda"):
                if r.get("creato") and r.get("campo", {}).get("n") in CREATI:
                    porte = list(_gate(pg.get("quando"))) + list(_gate(p.get("quando")))
                    problemi += [f"{where} step {i}: {e}" for e in controlla_creato(r, porte)]
                    if not pg.get("dopo"):
                        problemi.append(f"{where} step {i}: links «{r['creato']}», which the run creates: "
                                        f"the page must be dopo")
                else:
                    problemi += [f"{where} step {i}: {e}" for e in controlla_passo(key, rec, r)]
            passi.append({k: v for k, v in r.items() if v is not None})
        problemi += [f"{where}: {e}" for e in controlla_obiettivi(passi)]
        if pg.get("scheda"):
            titolo = next((p["valore"] for p in passi if p.get("campo", {}).get("n") == "titolo"), pg["titolo"])
            forma = recs.get(SCHEDA)
            if forma is None:
                problemi.append(f"{where}: the scheda's form {SCHEDA} is not in the catalogue")
                continue
            problemi += [f"{where}: {e}" for e in controlla_scheda(key, rec, {"scheda": pg["scheda"], "passi": passi}, forma)]
            # the drift gate on the opened scheda: its form against the one read (COMPILA.deriva(forma, impronta))
            out.append({"chiave": key, "scheda": pg["scheda"], "titolo": titolo, "forma": SCHEDA,
                        "impronta": catalogo.impronte(forma)[0], "apri": pg["apri"] or apri_di(key), "passi": passi})
        elif passi or pg.get("chiusura"):
            extra = {k: valuta(pg[k], ctx) if k != "nuovo" or isinstance(pg[k], str) else pg[k]
                     for k in ("record", "nuovo", "modale", "chiusura", "dopo") if pg.get(k)}
            if pg.get("nuovo"):
                try:
                    extra["ritrova"] = ritrova_di(pg["nuovo"], passi)
                except Problema as e:
                    problemi.append(f"{where}: {e}")
                if not pg.get("modale") and recs.get(key):
                    # found again saved (a resumed run): the drift gate compares the saved record's form
                    extra["impronta_esistente"] = catalogo.impronte(recs[key])[0]
            # the drift gate's expected form: catalogo.impronte's fp (COMPILA.deriva compares it in the page)
            out.append(dict({"chiave": key, "apri": pg["apri"] or apri_di(key), "impronta": catalogo.impronte(rec)[0],
                             "passi": passi}, **extra))
    # every page the dictionary fills has a recipe, or says why not
    fatte = {pg["chiave"] for pg in pagine} | ({SCHEDA} if any(pg.get("scheda") for pg in pagine) else set())
    for key, entries in dizionario.DIZIONARIO.items():
        if solo and key not in solo:
            continue
        if any(e["fa"] in (dizionario.TESTO, dizionario.SPUNTA, dizionario.SUA) for e in entries):
            if key not in fatte and key not in niente:
                problemi.append(f"{key}: the dictionary fills it, and no recipe or NIENTE says what happens")
    # One title per voce: a scheda is found again by its title (COMPILA.apriScheda: the read-back, a
    # resumed run), so two with the same title under one voce would be one
    visti = {}
    for e in out:
        if e.get("scheda"):
            k = (e["chiave"], e["scheda"], dizionario.fold(str(e["titolo"])))
            if k in visti:
                problemi.append(f"{e['chiave']} {e['scheda']}: two schede titled «{e['titolo']}»")
            visti[k] = True
    # A record under a new record the run creates (the new PdM percorso's attività): its `apri` names
    # that record as {"nuovo": kind}, opened by its title once saved, never by an id the portal has not
    # given it yet
    for e in out:
        apri = []
        for a in e.get("apri") or []:
            if isinstance(a, dict) and "esistente" in a:
                link, titolo = a.get("esistente"), a.get("titolo")
                if link not in ESISTENTI or not isinstance(titolo, str) or not titolo.strip() \
                        or set(a) != {"esistente", "titolo"}:
                    problemi.append(f"{e['chiave']}: opens a saved record as {json.dumps(a, ensure_ascii=False)}: write "
                                    f"{{\"esistente\": one of {', '.join(sorted(ESISTENTI))}, \"titolo\": its title on the list}}")
                    continue
                if f"SIDI.go('{ESISTENTI[link]}')" not in apri:   # its list, opened just before
                    problemi.append(f"{e['chiave']}: opens a saved {link} with no SIDI.go('{ESISTENTI[link]}') before it")
                    continue
                ritrova = {"link": link, "titolo": " ".join(titolo.split())}
                apri.append(f"COMPILA.apriNuovo({json.dumps(link)}, {json.dumps(ritrova, ensure_ascii=False)}, {{soloEsistente: true}})")
                e.setdefault("record", ritrova["titolo"])
                continue
            if isinstance(a, dict) and "nuovo" not in a:
                problemi.append(f"{e['chiave']}: an opener {json.dumps(a, ensure_ascii=False)} with neither "
                                "\"nuovo\" nor \"esistente\"")
                continue
            if isinstance(a, dict):
                # {"nuovo": kind}: the one record of that kind the plan creates; with several, {"nuovo": kind,
                # "titolo": "…"} names it by its title (a school's two new PdM percorsi)
                padri = [x for x in out if x.get("nuovo") == a["nuovo"] and x.get("ritrova")
                         and ("titolo" not in a or dizionario.fold(x["ritrova"]["titolo"]) == dizionario.fold(a["titolo"]))]
                if len(padri) != 1:
                    problemi.append(f"{e['chiave']}: opens the new {a['nuovo']}"
                                    + (f" «{a['titolo']}»" if "titolo" in a else "")
                                    + f" the plan creates, and the plan creates {len(padri)}"
                                    + ("" if "titolo" in a or len(padri) < 2 else ": name it, {\"nuovo\", \"titolo\"}"))
                    continue
                a = (f"COMPILA.apriNuovo({json.dumps(a['nuovo'])}, {json.dumps(padri[0]['ritrova'], ensure_ascii=False)}, "
                     "{soloEsistente: true})")
            apri.append(a)
        if e.get("apri") is not None and not isinstance(e["apri"], str):
            e["apri"] = apri
    if not solo:   # a partial plan (a rehearsal of some pages) may leave out the page that creates it
        problemi += creati_errori(out)
    # One title per list for new records: the same reason (COMPILA.apriNuovo finds a saved one by it)
    nuovi = {}
    for e in out:
        r = e.get("ritrova")
        if r:
            k = (e["chiave"], json.dumps(e.get("apri"), sort_keys=True), r["link"], json.dumps(r.get("dati"), sort_keys=True),
                 dizionario.fold(r["titolo"]))
            if k in nuovi:
                problemi.append(f"{e['chiave']}: two new records titled «{r['titolo']}» in one list")
            nuovi[k] = True
    # The pages that link what the run creates (`dopo`) after every other page, then the schede (their
    # voce's page saved, the reti and PdM percorsi they name created first: scheda-attivita.md, «Prima
    # di aprire la prima scheda»), the Chiusura last: Genera PTOF, then Pubblica. Stable: the rest
    # keeps its module order.
    out.sort(key=lambda e: 3 + CHIUSURA.index(e["chiusura"]) if e.get("chiusura") else 2 if e.get("scheda")
             else 1 if e.get("dopo") else 0)
    piano = {"generato": date.today().isoformat(), "risposte": impronta(risposte), "ptof": dict(PTOF), "pagine": out}
    return (None if problemi else piano), problemi


def _gia_spuntata(rec, k):
    v = next((x for x in rec.get("voci", []) if x["k"] == k), None)
    return bool(v and v.get("on"))


def apri_di(key):
    for k, how, why in catalogo.PAGINE:
        if k == key:
            return how
    return None


def impronta(risposte):
    return hashlib.sha256(json.dumps(risposte, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]


# ---------------------------------------------------------------- diff

def diff(a, b):
    """Lines saying what moved from plan a to plan b."""
    out = []
    from corsa import nome   # the run record's name of an entry
    pa = {nome(p): p for p in a["pagine"]}
    pb = {nome(p): p for p in b["pagine"]}
    for k in sorted(set(pa) | set(pb)):
        if k not in pb:
            out.append(f"- {k}: no longer filled")
            continue
        if k not in pa:
            out.append(f"+ {k}: now filled ({len(pb[k]['passi'])} steps)")
            continue
        sa = {_chiave_passo(p): p for p in pa[k]["passi"]}
        sb = {_chiave_passo(p): p for p in pb[k]["passi"]}
        for s in sorted(set(sa) | set(sb)):
            if s not in sb:
                out.append(f"- {k} {s}")
            elif s not in sa:
                out.append(f"+ {k} {s}: {_breve(sb[s])}")
            elif sa[s] != sb[s]:
                out.append(f"~ {k} {s}: {_breve(sa[s])} -> {_breve(sb[s])}")
    return out


def _chiave_passo(p):
    if p["fa"] == "voce":
        return p["voce"]
    if p["fa"] == "rimuovi":
        return "rimuovi " + p["riga"]
    if p["fa"] == "obiettivo":
        return f"obiettivo {p['area']} {p['valore'][:60]}"
    return json.dumps(p["campo"], ensure_ascii=False, sort_keys=True)


def _breve(p):
    v = {k: p[k] for k in ("valore", "spunta", "stato", "approfondimento") if k in p}
    s = json.dumps(v, ensure_ascii=False)
    return s if len(s) < 140 else s[:137] + "…"


# ---------------------------------------------------------------- CLI

def _risposte(path):
    return dm.carica_risposte(path) if path else {}


def cmd_genera(argv):
    if not argv:
        sys.exit("usage: piano genera RISPOSTE [--out FILE]")
    out = Path(argv[argv.index("--out") + 1]) if "--out" in argv else OUT
    piano, problemi = genera(_risposte(argv[0]))   # their answers' own errors among them (dm.risposte_errori)
    for b in problemi:
        print(b)
    if problemi:
        sys.exit(f"\n{len(problemi)} problem(s): no plan written")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(piano, ensure_ascii=False, indent=1) + "\n")
    n = sum(len(p["passi"]) for p in piano["pagine"])
    print(f"{out}: {len(piano['pagine'])} pages, {n} steps")


def cmd_check(argv):
    piano, problemi = genera(_risposte(argv[0] if argv else None))
    from piano import formato
    doc = rav.carica()   # the RAV the recipes tick pairs of (none yet: a recipe that ticks one is refused)
    problemi = problemi + trattenuti_errori() + formato.errori_dati() + formato.errori_gate() + (rav.errori(doc) if doc is not None else [])
    for b in problemi:
        print(b)
    print(f"\n{len(problemi)} problem(s)")
    sys.exit(1 if problemi else 0)


def cmd_diff(argv):
    a, b = (json.loads(Path(x).read_text()) for x in argv[:2])
    for line in diff(a, b):
        print(line)


def cmd_conta(_):
    pagine, niente = ricette()
    n = sum(len(p["passi"]) for p in pagine)
    held = trattenuti()
    print(f"{len(pagine)} page recipes, {n} steps; {len(niente)} pages left with a reason; "
          f"{len(held)} things held ({sum(t['quanti'] for t in held)} boxes, rows or records)")
    for t in held:
        print(f"  {t['tipo']:8} {t['chiave']}: {t['cosa']} ×{t['quanti']}")


def main(argv):
    cmds = {"genera": cmd_genera, "check": cmd_check, "diff": cmd_diff, "conta": cmd_conta}
    if argv and argv[0] not in cmds:
        sys.exit(__doc__)
    cmds[argv[0] if argv else "conta"](argv[1:])
