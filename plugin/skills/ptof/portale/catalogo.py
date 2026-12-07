#!/usr/bin/env python3
"""The catalogue of SIDI's PTOF pages: what crawl.js read, kept in the repo and checked.

Modelled on impresa-in-un-minuto's catalogue (catalogue/README.md there): one file per page with
every field as data, a fingerprint of each page's structure, a drift check against a later crawl,
and a dictionary (dizionario.py) that says, for every field, what goes in it and which guide says so.

    python3 portale/catalogo.py import [FILE]   read the newest ~/Downloads/sidi-catalogo-*.json (or
                                                FILE), refuse it if it holds a private term, write
                                                portale/catalogo/pagine/<key>.json and drift.json
    python3 portale/catalogo.py drift [FILE]    compare a new export with the stored pages; writes
                                                nothing. Structure changed = the Ministry changed
                                                the page; state changed = someone filled it
    python3 portale/catalogo.py check           every field and voce of every stored page has an
                                                entry in dizionario.py, and the dictionary holds
                                                (sources found, guide texts within the limits,
                                                the voci the guides name on the page);
                                                every page in PAGINE is stored or says why not;
                                                every link on a stored page that opens a form is
                                                in APERTURE (so no detail form goes unnoticed).
                                                Exit 1 on a gap
    python3 portale/catalogo.py check --pagina KEY [--pagina KEY…]
                                                only these pages (a glob: curricolo/19*), with their
                                                copies, blank forms and pop-ups: a school whose
                                                guides are written page by page (portale/bozza.py)
                                                holds what is done while the rest is still to write.
                                                The questions and the plan's held items are checked
                                                whole, as without --pagina
    python3 portale/catalogo.py count [--write] the scoreboard; --write puts it in
                                                portale/catalogo/README.md between the markers
    python3 portale/catalogo.py pagine          PAGINE: every key, how to open it in the pane
    python3 portale/catalogo.py ricostruisci [TRANSCRIPT...]
                                                when the pane drops the export download: rebuild
                                                it from the SIDICAT parts crawl.js printed
                                                (SIDI.catalogoTesto / catalogoParte), found in the
                                                newest session transcripts, into ~/Downloads
    python3 portale/catalogo.py rilettura       the read-back after the head teacher fills the portal and a
                                                new crawl is imported: every box a guide gives a
                                                text for, left empty, full to its limit, or at a
                                                length a server cut would leave; the guides' picks
                                                not ticked. Like the SUE's second read on a fresh
                                                load: a value counts only once it reads back
    python3 portale/catalogo.py impronte        recompute the stored fingerprints after impronte()
                                                changes (what counts as structure); reads nothing new

Private terms: the maintainer's list (private_terms.py: ~/.config/ptof/private-terms.txt or $PTOF_PRIVATE_TERMS,
else impresa-in-un-minuto's), whole words, one per line. A login name must never reach the repo;
a refusal names the list's line, never the term.
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scuola  # noqa: E402  (where the school's files are: before dizionario, which is the school's)
import dizionario  # noqa: E402
from dizionario import fold  # noqa: E402

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
CAT = scuola.CATALOGO
PAG = CAT / "pagine"

# Every page and detail form, in portal order: key, how to reach it in the pane (sidi.js calls,
# each followed by a 2 s wait), and, for a form that cannot be opened without creating a record,
# why it is not crawled (None = crawl it). Detail keys are the list page's key plus a name.
G = "SIDI.go"
PAGINE = [
    ("home", f"{G}('home')", None),
    ("home/gestione", f"{G}('home'); {G}('home/gestione') (Gestisci piano: a page, every button on it blocked)", None),
    ("home/storico-piano", f"{G}('home'); {G}('home/storico-piano')", None),
    ("scuola-contesto/03", f"{G}('scuola-contesto'); {G}('scuola-contesto/03')", None),
    ("scuola-contesto/02", f"{G}('scuola-contesto/02')", None),
    ("scuola-contesto/04", f"{G}('scuola-contesto/04')", None),
    ("scuola-contesto/05", f"{G}('scuola-contesto/05')", None),
    ("scelte-strategiche/02", f"{G}('scelte-strategiche'); {G}('scelte-strategiche/02')", None),
    ("scelte-strategiche/03", f"{G}('scelte-strategiche/03')", None),
    ("scelte-strategiche/04", f"{G}('scelte-strategiche/04')", None),
    ("scelte-strategiche/04/percorso", "from 04: SIDI.open('prgpercorso', 1)", None),
    ("scelte-strategiche/04/attivita", "from the percorso: SIDI.open('prgattivita', 1)", None),
    ("scelte-strategiche/05", f"{G}('scelte-strategiche/05')", None),
    ("scelte-strategiche/05/area-01", "from 05: SIDI.open('codarea', '01')", None),
    ("scelte-strategiche/05/area-02", "from 05: SIDI.open('codarea', '02')", None),
    ("scelte-strategiche/05/area-03", "from 05: SIDI.open('codarea', '03')", None),
    ("scelte-strategiche/05/area-05", "from 05: SIDI.open('codarea', '05')", None),
    ("scelte-strategiche/05/area-07", "from 05: SIDI.open('codarea', '07')", None),
    ("scelte-strategiche/05/area-09", "from 05: SIDI.open('codarea', '09')", None),
    ("scelte-strategiche/05/area-05/percorso",
     "from area-05: the first Percorsi curricolari row's edit icon (data-codpercorso 01; every row's "
     "data-progpercorso is 0, no percorso saved, so it opens a blank one: SIDI.nuovo = 'progpercorso', "
     "SIDI.allow('nuovo'), then the click). Read 6 December 2026 and left unsaved: the area still showed every "
     "progpercorso 0 after. Guida Operativa p. 33", None),
    ("scelte-strategiche/05/area-05/percorso-extracurricolare",
     "from area-05: «Aggiungi percorso extracurricolare» (data-progpercorsoxc 0, as above). Read 6 December 2026 "
     "and left unsaved. Guida Operativa pp. 32-35", None),
    ("scelte-strategiche/07", f"{G}('scelte-strategiche/07')", None),
    ("scelte-strategiche/07/progetto", "from 07: SIDI.open('prg', 19444) (a project: data-prg)", None),
    ("scelte-strategiche/08", f"{G}('scelte-strategiche/08')", None),
    ("curricolo/02", f"{G}('curricolo'); {G}('curricolo/02')", None),
    ("curricolo/04", f"{G}('curricolo/04')", None),
    ("curricolo/04/obiettivo", "from 04: SIDI.open('obiettivo', '01') (ed. civica, EE nucleo 01 traguardo 01)", None),
    ("curricolo/04/obiettivo-mm",
     "from 04: SIDI.open('dettaglioobiettivo', {ciclo: 'MM', nucleo: '01', traguardo: '01', obiettivo: '01'}) "
     "(ed. civica, secondaria: the same form with Classe I-III, so a fingerprint of its own)", None),
    ("curricolo/04/iniziativa",
     "from 04: the one Iniziativa di sensibilizzazione's edit icon, SIDI.open('prginiziativa', 1) "
     "(data-prginiziativa 1 is the record; 0 is Aggiungi, a new one: never)", None),
    ("curricolo/03", f"{G}('curricolo/03')", None),
    ("curricolo/08", f"{G}('curricolo/08')", None),
    ("curricolo/08/valutazioni", "from 08: SIDI.open('ordine', 'IP')", None),
    ("curricolo/06", f"{G}('curricolo/06')", None),
    ("curricolo/06/ampliamento", "from 06: SIDI.open('attivita', 30)", None),
    ("curricolo/07", f"{G}('curricolo/07')", None),
    ("curricolo/07/attivita", "from 07: SIDI.open('progattivita', 3) (a 2022/23 activity, read-only: dettaglioprecedente; 20 of 22 fields disabled. The form for a "
     "new activity opens only through Aggiungi, a new record, and was not read)", None),
    ("curricolo/09", f"{G}('curricolo/09')", None),
    ("curricolo/09/risorse-interne", "from 09: SIDI.open('action', '/PTOF/curricolo/dettaglio/09/risorseInterne')", None),
    ("curricolo/09/risorse-esterne", "from 09: SIDI.open('action', '/PTOF/curricolo/dettaglio/09/risorseEsterne')", None),
    ("curricolo/17", f"{G}('curricolo/17')", None),
    ("curricolo/15", f"{G}('curricolo/15')", None),
    ("curricolo/15/azione", "from 15: SIDI.open('azione-principale', 1)", None),
    ("curricolo/16", f"{G}('curricolo/16')", None),
    ("curricolo/16/modulo", "from 16: SIDI.open('modulo-principale', 1)", None),
    ("curricolo/18", f"{G}('curricolo/18')", None),
    ("curricolo/19", f"{G}('curricolo/19')", None),
    ("curricolo/20", f"{G}('curricolo/20')", None),
    ("curricolo/scheda-attivita", "from 17: COMPILA.apriScheda('ITZ|001|2|1') (Aggiungi attività: a new scheda, id 0; read "
     "6 December 2026 with the maintainer signed in and left unsaved: opening it creates nothing, the voce still listed 0 activities "
     "after. The same form under every Lista attività voce, Guida Operativa pp. 78-79, 98-101)", None),
    ("curricolo/18/percorso", "from 18: «Aggiungi percorso» (data-percorso 0, as for area-05's percorsi). Read 6 "
     "December 2026 and left unsaved (the list still empty after); secondo ciclo, does not apply", None),
    ("modello-organizzativo/07", f"{G}('modello-organizzativo'); {G}('modello-organizzativo/07')", None),
    ("modello-organizzativo/02", f"{G}('modello-organizzativo/02')", None),
    ("modello-organizzativo/03", f"{G}('modello-organizzativo/03')", None),
    ("modello-organizzativo/04", f"{G}('modello-organizzativo/04')", None),
    ("modello-organizzativo/04/rete", "from 04: SIDI.open('progrete', 1)", None),
    ("modello-organizzativo/05", f"{G}('modello-organizzativo/05')", None),
    ("modello-organizzativo/05/attivita", "from 05: SIDI.open('.btn-dettaglio-pfpd', 1)", None),
    ("modello-organizzativo/06", f"{G}('modello-organizzativo/06')", None),
    ("modello-organizzativo/06/attivita", "from 06: SIDI.open('.btn-dettaglio-pfata', 1)", None),
    ("monitoraggio/01", f"{G}('monitoraggio')", None),
]

# Every link on a crawled page that opens another form: (page, start of its data attributes as
# crawl.js keeps them, the PAGINE keys it opens or None, why). `check` fails on a link this does not
# name, so a form behind a row's edit icon can't be missed the way the Iniziative di
# sensibilizzazione and the Contenuti e curricoli percorsi were on the first pass. Delete buttons
# and modals' own buttons are left out: they open nothing to read.
SCHEDA = ["curricolo/scheda-attivita"]
APERTURE = [
    ("home/gestione", "show", None, "Gestisci piano's own modals (modes, Genera PTOF, publishing): read with the page, every button blocked"),
    ("scelte-strategiche/02", "area anno", None, "a year tab of the same page (2025/26, 2027/28): the same fields"),
    ("scelte-strategiche/02", "id anno", None, "Importa priorità e traguardi dal RAV: blocked, it writes (map, incident)"),
    ("scelte-strategiche/04", "dettaglio prgpercorso", ["scelte-strategiche/04/percorso"], ""),
    ("scelte-strategiche/04/percorso", "areaindex", None, "an obiettivo di processo row, edited in place on the percorso"),
    ("scelte-strategiche/04/percorso", "islavorabile", None, "Aggiungi nuovo obiettivo di processo: a row in place on the percorso"),
    ("scelte-strategiche/04/percorso", "dettaglio prgattivita", ["scelte-strategiche/04/attivita"], ""),
    ("scelte-strategiche/05", "dettaglio codarea", [f"scelte-strategiche/05/area-0{n}" for n in (1, 2, 3, 5, 7, 9)], ""),
    ("scelte-strategiche/05/area-05", "dettaglio-percorso ", ["scelte-strategiche/05/area-05/percorso"], ""),
    ("scelte-strategiche/05/area-05", "dettaglio-percorsoxc", ["scelte-strategiche/05/area-05/percorso-extracurricolare"], ""),
    ("scelte-strategiche/07", "dettaglio prg", ["scelte-strategiche/07/progetto"], ""),
    ("curricolo/04", "dettaglioobiettivo", ["curricolo/04/obiettivo", "curricolo/04/obiettivo-mm"], ""),
    ("curricolo/04", "dettaglioiniziativa", ["curricolo/04/iniziativa"], ""),
    ("curricolo/06", "attivita", ["curricolo/06/ampliamento"], ""),
    ("curricolo/07", "dettaglio-precedente", ["curricolo/07/attivita"], ""),
    ("curricolo/08", "ordine", ["curricolo/08/valutazioni"], ""),
    ("curricolo/09", "action", ["curricolo/09/risorse-interne", "curricolo/09/risorse-esterne"], ""),
    ("curricolo/09", "attivita", SCHEDA, ""),
    ("curricolo/15", "azione-principale", ["curricolo/15/azione"], ""),
    ("curricolo/16", "attivita", SCHEDA, ""),
    ("curricolo/16", "modulo-principale", ["curricolo/16/modulo"], ""),
    ("curricolo/17", "attivita", SCHEDA, ""),
    ("curricolo/18", "percorso", ["curricolo/18/percorso"], ""),
    ("curricolo/19", "attivita", SCHEDA, ""),
    ("curricolo/20", "attivita", SCHEDA, ""),
    ("modello-organizzativo/02", "cod prg", None, "a funzionigramma row, edited in the page's own modal (its fields are in this record)"),
    ("modello-organizzativo/04", "progrete", ["modello-organizzativo/04/rete"], ""),
]


# A list's other records, crawled once each and held to the first one's fingerprint, the way
# impresa-in-un-minuto keeps a section seen twice as `same_as`: one record per list was crawled
# on the first pass, and "the others share its form" was an assumption. (copy key, the PAGINE key
# it must equal, how to open it, {field name: why it may differ}.) A copy whose fingerprint differs,
# once those fields are set aside, fails `check` with the diff: the form changes with the record (an
# ordine, a year), so it needs its own entry in PAGINE.
COPIE = [
    ("scelte-strategiche/04/percorso#2", "scelte-strategiche/04/percorso", "from 04: SIDI.open('prgpercorso', 2)", {}),
    ("scelte-strategiche/04/attivita#2", "scelte-strategiche/04/attivita",
     "from percorso 2: SIDI.open('prgattivita', 1) (percorso 1 has one attività)", {}),
    ("scelte-strategiche/07/progetto#2", "scelte-strategiche/07/progetto", "from 07: SIDI.open('prg', 10397) (linea M4C1I3.2)", {}),
    ("curricolo/04/obiettivo#2", "curricolo/04/obiettivo", "from 04: SIDI.open('obiettivo', '02')", {}),
    ("curricolo/04/obiettivo-mm#2", "curricolo/04/obiettivo-mm",
     "from 04: SIDI.open('dettaglioobiettivo', {ciclo: 'MM', nucleo: '03', traguardo: '12', obiettivo: '03'}) (the last)", {}),
    ("curricolo/06/ampliamento#2", "curricolo/06/ampliamento", "from 06: SIDI.open('attivita', 86)", {}),
    ("curricolo/07/attivita#2", "curricolo/07/attivita", "from 07: SIDI.open('progattivita', 1) in ambito 03",
     {"radioAzione": "the azioni of the record's own ambito: ambito 01 lists #1-#13, ambito 02 #14-#24, ambito 03 #25-#35"}),
    ("curricolo/07/attivita#3", "curricolo/07/attivita", "from 07: SIDI.open('progattivita', 5) in ambito 02",
     {"radioAzione": "the azioni of the record's own ambito: ambito 01 lists #1-#13, ambito 02 #14-#24, ambito 03 #25-#35"}),
    ("curricolo/15/azione#2", "curricolo/15/azione", "from 15: SIDI.open('azione-principale', 2) (ordine -E)", {}),
    ("curricolo/16/modulo#2", "curricolo/16/modulo", "from 16: SIDI.open('modulo-principale', 2)", {}),
    ("modello-organizzativo/04/rete#2", "modello-organizzativo/04/rete", "from 04: SIDI.open('progrete', 2)", {}),
    ("modello-organizzativo/05/attivita#2", "modello-organizzativo/05/attivita", "from 05: SIDI.open('.btn-dettaglio-pfpd', 2)", {}),
    ("modello-organizzativo/06/attivita#2", "modello-organizzativo/06/attivita", "from 06: SIDI.open('.btn-dettaglio-pfata', 2)", {}),
    # curricolo/08/valutazioni has no copy: the school has one ordine (IP), so one record.
    # The scheda attività under the other four checklist pages (read under ITZ first): opened from a voce
    # no one has saved, with the page's own «modifiche non salvate» question answered yes, left unsaved
    # (each page read again after: same ticks, no activity), 6 December 2026, afternoon.
    ("curricolo/scheda-attivita#BEN", "curricolo/scheda-attivita",
     "from 19: «Aggiungi attività» of BEN|002|1|1 (SIDI.allow('aggiungi'))", {}),
    ("curricolo/scheda-attivita#CON", "curricolo/scheda-attivita",
     "from 16: «Aggiungi attività» of CON|002|10|1 (SIDI.allow('aggiungi'))", {}),
    ("curricolo/scheda-attivita#PRT", "curricolo/scheda-attivita",
     "from 20: «Aggiungi attività» of PRT|001|1|1 (SIDI.allow('aggiungi'))", {}),
    ("curricolo/scheda-attivita#INC", "curricolo/scheda-attivita",
     "from 09: «Aggiungi attività» of INC|003|11|1 (SIDI.allow('aggiungi'))", {}),
]


# The side menu, held to PAGINE the way impresa-in-un-minuto's wizard.js lists every operation the
# comune offers: a menu entry the Ministry adds must fail `check` until it is crawled or named here.
# Read from two sources: the offline copies' markup (`banco.py leggi` writes catalogo/menu.json, the
# copies' HTML comments left out: the portal comments out monitoraggio/02, /03, /06) and, since
# 6 December 2026, each crawled record's own `menuVoci` (crawl.js). Every menu entry must be a
# PAGINE key or be named here with why it is not a page to read; every menu page in PAGINE must
# show in some menu read.
MENU_ALTRI = {
    "curricolo/01": "Introduzione: the 2022-25 plan's menu, shown only on the read-only 2022/23 PNSD activity "
                    "(curricolo/07/attivita, dettaglioprecedente); no 2025-28 page's menu lists it",
    "curricolo/11": "Aspetti generali: the 2022-25 plan's menu, as curricolo/01",
    "monitoraggio/02": "an empty link (no text) after Scelte strategiche's side menu, nothing to click; the "
                       "Monitoraggio area has one page, Introduzione (monitoraggio/01; map, Monitoraggio)",
}
MENU = CAT / "menu.json"
MENU_PAGINA = re.compile(r"^[a-z-]+/\d\d$")


def menu_html(html):
    """The side menu's links in a page's markup: [(path, text)], HTML comments left out. The menu is
    the `menu-list` div, up to the tag that closes it (divs counted)."""
    h = re.sub(r"<!--.*?-->", "", html, flags=re.S)
    m = re.search(r'<div\b[^>]*class="[^"]*\bmenu-list\b', h)
    if not m:
        return []
    livello, fine = 0, len(h)
    for t in re.finditer(r"<(/?)div\b", h[m.start():]):
        livello += -1 if t.group(1) else 1
        if livello == 0:
            fine = m.start() + t.end()
            break
    blocco = h[m.start():fine]
    return [(p, re.sub(r"<[^>]+>|\s+", " ", t).strip())
            for p, t in re.findall(r'<a\b[^>]*\bdata-path="([^"]*)"[^>]*>(.*?)</a>', blocco, re.S)]


def menu_letti(recs=None):
    """Every menu path read, with where: {path: {"t": text, "dove": [keys]}} from menu.json and the
    records' `menuVoci`."""
    recs = recs if recs is not None else stored()
    if MENU.exists():
        out = json.loads(MENU.read_text())
    else:   # a school with no bench of its own: the portal's menu as the engine read it (scopri.py)
        import scopri
        out = scopri.menu_struttura()
    out = {p: {"t": v.get("t", ""), "dove": list(v.get("dove", []))} for p, v in out.items()}
    for key, r in recs.items():
        for v in r.get("menuVoci") or []:
            e = out.setdefault(v["p"], {"t": v.get("t", ""), "dove": []})
            if key not in e["dove"]:
                e["dove"].append(key)
    return out


def menu_errori(recs=None):
    """A menu entry neither in PAGINE nor in MENU_ALTRI, a MENU_ALTRI entry no menu shows, a menu page of
    PAGINE no menu read lists. Nothing when no menu has been read at all (no menu.json, no menuVoci)."""
    letti = menu_letti(recs)
    if not letti:
        return []
    keys = {k for k, _, _ in PAGINE}
    out = [f"menu: «{v['t'] or '(no text)'}» ({p}, on {', '.join(sorted(v['dove'])[:3])}) is neither in PAGINE nor "
           "in MENU_ALTRI: a page the Ministry added? Crawl it or name it" for p, v in sorted(letti.items())
           if p not in keys and p not in MENU_ALTRI]
    out += [f"MENU_ALTRI names {p}, which no menu read shows" for p in MENU_ALTRI if p not in letti]
    out += [f"menu: {k} is in PAGINE but no menu read lists it" for k in sorted(keys)
            if MENU_PAGINA.match(k) and k not in letti]
    return out


# Attachment slots («Eventuale allegato»), one by one, as SUE maps every slot of its attachments
# screen: read from the offline copies (`banco.py leggi` writes catalogo/allegati.json, the slots of
# each page in page order with the file attached now, "" for none) and, since 6 December 2026, from
# each crawled record's own `allegati` (crawl.js), which wins for its page. dizionario.ALLEGATI gives
# every slot a state; `check` fails on a slot with no entry or an entry with no slot.
ALLEGATI_JSON = CAT / "allegati.json"


def allegati_html(html):
    """The page's «Eventuale allegato» slots in order, each the name of the file attached now ("" for
    none): the slot's `pan-file-presente` panel, shown or not, and the name after «Allegato:»."""
    h = re.sub(r"<!--.*?-->", "", html, flags=re.S)
    out = []
    for m in re.finditer(r"Eventuale allegato\s*</button>", h):
        seg = h[m.end():m.end() + 4000]
        nxt = seg.find("Eventuale allegato")
        seg = seg[:nxt] if nxt > 0 else seg
        shown = re.search(r'class="pan-file-presente"\s*style="display:\s*block', seg)
        nome = re.search(r'allegato_title_span">Allegato:</span>(.*?)(?:<script|$)', seg, re.S)
        nome = re.sub(r"<[^>]+>|\s+", " ", nome.group(1)).strip() if shown and nome else ""
        out.append(nome)
    return out


def allegati_letti(recs=None):
    """{page: [file or ""]} for every page with a slot (lists' copies left out: held to their first record)."""
    recs = recs if recs is not None else stored()
    out = json.loads(ALLEGATI_JSON.read_text()) if ALLEGATI_JSON.exists() else {}
    for key, r in recs.items():
        if "#" not in key and r.get("allegati") is not None:
            out[key] = list(r["allegati"])
    return {k: v for k, v in out.items() if v}


def base_key(key):
    """A copy's key without its #n: the form it is a record of."""
    return key.split("#")[0]


def copie(recs=None):
    """Each copy in COPIE: not crawled, the same form as its first record, or what differs."""
    recs = recs if recs is not None else stored()
    out = []
    for key, canon, how, varia in COPIE:
        if key not in recs:
            out.append(f"copy not crawled: {key}  ({how})")
        elif canon not in recs:
            out.append(f"copy {key}: its first record {canon} is not stored")
        else:
            a, b = (senza(recs[k], varia) for k in (canon, key))
            if impronte(a)[0] != impronte(b)[0]:
                out.append(f"copy {key} is not the same form as {canon}: "
                           + json.dumps(diff(a, b).get("struttura", {}), ensure_ascii=False)[:400])
    return out


# The blank form of a list the plan adds a record to (its «Aggiungi», data-<attr>="0"), read once on
# the portal and left unsaved, 6 December 2026 (each list showed the same records after). (key, the
# saved record's key, how it was opened, why it differs from the saved record or None when it must
# be the same form). The plan's drift gate compares a new record with the blank form's fingerprint
# (piano: NUOVO), and checks its steps against the blank form's boxes. Until then the gate compared
# a new record with a saved one: right for three lists, wrong for the PdM percorso.
NUOVI = [
    ("scelte-strategiche/04/percorso#nuovo", "scelte-strategiche/04/percorso",
     "from 04: «Aggiungi nuovo Percorso» (data-prgpercorso 0)",
     "a new percorso has no «Aggiornamento del percorso» (flagAggiornamento and its Modalità di monitoraggio, Esiti, "
     "Riprogettazione: the page shows them only on a percorso from a previous year, hidden aggiornamentoProposto, and "
     "its Salva asks for them only then) and no «Aggiungi Attività» link until it is saved: «È possibile aggiungere un "
     "attività solo dopo aver creato il percorso»"),
    ("scelte-strategiche/04/attivita#nuovo", "scelte-strategiche/04/attivita",
     "from percorso 1: «Aggiungi Attività» (data-prgattivita 0)", None),
    ("modello-organizzativo/04/rete#nuovo", "modello-organizzativo/04/rete",
     "from 04: «Aggiungi Rete/convenzione» (data-progrete 0)", None),
    ("modello-organizzativo/05/attivita#nuovo", "modello-organizzativo/05/attivita",
     "from 05: «Aggiungi attività» (.btn-add-pfpd)", None),
]


def nuovi(recs=None):
    """Each blank form in NUOVI: not crawled, or not the same form as its saved record when it should be
    (or the same when NUOVI says it differs: then the reason is stale)."""
    recs = recs if recs is not None else stored()
    out = []
    for key, canon, how, differisce in NUOVI:
        if key not in recs:
            out.append(f"blank form not crawled: {key}  ({how})")
        elif canon not in recs:
            out.append(f"blank form {key}: its saved record {canon} is not stored")
        else:
            uguale = impronte(recs[canon])[0] == impronte(recs[key])[0]
            if not uguale and not differisce:
                out.append(f"blank form {key} is not the same form as {canon}: "
                           + json.dumps(diff(recs[canon], recs[key]).get("struttura", {}), ensure_ascii=False)[:400])
            if uguale and differisce:
                out.append(f"blank form {key} is now the same form as {canon}: NUOVI's reason is stale")
    return out


def senza(rec, nomi):
    """A record without the fields named: what a copy may show differently and still be the same form."""
    return {**rec, "campi": [f for f in rec.get("campi", []) if f.get("n") not in nomi]}


def aperture(recs=None):
    """Links that open a form and that APERTURE does not name, or names with a key PAGINE lacks."""
    recs = recs if recs is not None else stored()
    keys = {k for k, _, _ in PAGINE}
    out = [f"APERTURE names {k}, which is not in PAGINE" for _, _, ks, _ in APERTURE for k in ks or [] if k not in keys]
    out += [f"COPIE: {c} is not in PAGINE" for _, c, _, _ in COPIE if c not in keys]
    for key, rec in recs.items():
        key = base_key(key)
        for a in rec.get("azioni", []):
            d = (a.get("d") or "") + " "
            if not d.strip() or a.get("mod") or "delete" in (a.get("guard") or ""):
                continue
            if not any(p == key and d.startswith(pre) for p, pre, _, _ in APERTURE):
                out.append(f"{key}: «{a.get('t', '')[:50]}» (data-{a['d'].split()[0]}) opens a form APERTURE does not name")
    return out


# Field names whose labels, values or options are the school's own data (its reti, PdM percorsi,
# plessi, labs, the offices already listed, the RAV obiettivi on a PdM percorso), not the Ministry's
# form: a new rete or percorso changes them, and a list with no rows has no such field at all. They
# count as state in the fingerprints, never as structure, not even by being there.
DATI = {"retiCollegate", "percorsiCollegati", "pubblicato", "flgPubGrfStuInd", "flgPubGrfClaInd", "selectedVal",
        "cdcSel", "risorseMateriali[].listaAttrezzature[].flagHasScuola", "listaAree[].obiettiviRav[].flgChecked"}

# Grid choices whose rows (`righe`, the row's text: crawl.js riga) are the school's own records: its
# RAV pairs on a PdM percorso and an ampliamento initiative, its PNRR projects, its funzionigramma.
# Their rows are state; every other grid's rows (Spazi e infrastrutture's voci, the obiettivi
# formativi, the STEM metodologie) are the Ministry's form, structure like a label.
# DATI fields that are a pop-up's own select: the box, its label and its group are the Ministry's form;
# only its options are state (the figures and services the school has not used yet; the classi di
# concorso the server sends for an ordine). The generic structure keeps the box, not the options.
DATI_OPZIONI = {"selectedVal", "cdcSel"}

RIGHE_DATI = {"listaAreePriorita[].prioritaRows[].flagHasPercorso", "prioritaStrategiche.aree[].rows[].checked",
              "lineeInvestimento[].listaProgetti[].flagHasScuola", "attivitaList[].checked", "periodo[].checked",
              # scelte-strategiche/03: each obiettivo formativo's row ends with the school's «Attività di
              # ampliamento collegate» titles (found by the cold review, 7 December 2026)
              "lista[].checked"}


# Actions that are the school's data on one page (key, start of the text): on a PdM percorso, one
# button per area di processo that holds an obiettivo ("Ambiente di apprendimento 1", "Inclusione e
# differenziazione RAV"), so which areas show depends on the obiettivi the school put there.
AREE_PROCESSO = ("Curricolo, progettazione e valutazione", "Ambiente di apprendimento", "Inclusione e differenziazione",
                 "Continuità e orientamento", "Orientamento strategico e organizzazione della scuola",
                 "Sviluppo e valorizzazione delle risorse umane", "Integrazione con il territorio e rapporti con le famiglie")
AZIONI_DATI = {"scelte-strategiche/04/percorso": AREE_PROCESSO}

# A checklist voce's saved activities (the scheda attività): one row each, with Modifica and Elimina
# (data-attivita = its id). They are the school's records, state: a voce with none has no such
# buttons, so the first scheda saved must not look like a new form (found live, 7 December 2026).
RIGA_ATTIVITA = {("Modifica", "attivita"), ("Elimina", "attivita")}


def fnv(s):
    """FNV-1a, 64 bits, 16 hex digits: the same hash crawl.js uses."""
    h, b = 0xcbf29ce484222325, s.encode("utf-16-le")
    for i in range(0, len(b), 2):   # UTF-16 code units, as charCodeAt
        h = ((h ^ (b[i] | b[i + 1] << 8)) * 0x100000001b3) & 0xffffffffffffffff
    return f"{h:016x}"


def azione_t(t):
    """An action's text as structure: digits out ("Percorsi totali: 2"), cut at 30 characters (before
    the month in "Personale Docente Dato estratto a novembre 2026")."""
    return re.sub(r"\d+", "#", t or "")[:30]


def impronte(rec):
    """(fp, statoFp) of a record. fp is the Ministry's form only: field names, kinds, labels, limits,
    options, voci and actions. What the school puts in it is state: values, counts, lists' rows and
    headers ("Attività totali: 33"), the DATI fields, a repeatable voce's second copy."""
    s, st = set(), []
    for f in rec.get("campi", []):
        n = f.get("n") or ""
        if n in DATI:
            st.append("|".join(str(f.get(k, "")) for k in ("n", "l", "v", "opt", "x", "on")))
        else:
            s.add("|".join([n, f.get("k", ""), f.get("l", ""), "*" if f.get("req") else "", str(f.get("max", "")),
                            str(f.get("v", "")), "/".join(f.get("opt") or []), str(f.get("mod", ""))]))
        if f.get("righe"):   # only when read (crawls from 5 December 2026 have none): old prints stand
            (st.append if n in DATI or n in RIGHE_DATI else s.add)(n + "|righe|" + "/".join(f["righe"]))
        st.append("|".join(str(f.get(k, "")) for k in ("n", "l", "v", "on", "pieni", "len", "val", "x")))
    for v in rec.get("voci") or []:
        if v["k"].split("|")[-1] in ("", "1"):
            s.add("|".join([v["k"], v.get("l", ""), str(v.get("tipo", ""))]))
        st.append("|".join(str(v.get(k, "")) for k in ("k", "on", "stato", "len", "att")))
    s.add("/".join(rec.get("statiVoce") or []))
    dati_az = AZIONI_DATI.get(base_key(rec.get("key") or ""), ())
    for a in rec.get("azioni", []):
        if (a.get("t"), a.get("d")) in RIGA_ATTIVITA:
            st.append(a.get("t") or "")
            continue
        if not a.get("d") and (a.get("t") or "").startswith(dati_az or "\0"):
            st.append(a.get("t") or "")
            continue
        s.add("|".join([azione_t(a.get("t")), a.get("d") or "", a.get("path") or "", a.get("href") or ""]))
        if azione_t(a.get("t")) != (a.get("t") or "")[:30]:   # its count or date is state
            st.append(a.get("t") or "")
    st += ["/".join(x.get("col", [])) + "|" + str(x.get("righe")) for x in rec.get("tabelle", [])]
    return fnv("\n".join(sorted(s))), fnv("\n".join(st))


def fname(key):
    return key.replace("/", "_").replace("#", "--") + ".json"


def private_terms():
    """the maintainer's private terms (private_terms.py: the PTOF's list, else impresa-in-un-minuto's)."""
    import private_terms as pt
    return pt.load()


def private_hits(text, terms):
    """The list's line numbers whose term is in text, never the terms: a message may be logged."""
    import private_terms as pt
    return pt.hits(text, terms)


def newest_export():
    found = sorted((Path.home() / "Downloads").glob("sidi-catalogo-*.json"), key=lambda p: p.stat().st_mtime)
    if not found:
        sys.exit("no ~/Downloads/sidi-catalogo-*.json: in the pane SIDI.allow('catalogo'); SIDI.catalogoEsporta()")
    return found[-1]


def load_export(path):
    raw = Path(path).read_text()
    data = json.loads(raw)
    pagine = data.get("pagine") if isinstance(data, dict) else None
    if not isinstance(pagine, list) or not all(isinstance(p, dict) and p.get("key") and p.get("fp") for p in pagine):
        sys.exit(f"{path}: not a crawl.js export (no pagine with key and fp)")
    return raw, pagine


def stored():
    return {json.loads(p.read_text())["key"]: json.loads(p.read_text()) for p in sorted(PAG.glob("*.json"))}


def field_ids(rec):
    out = {}
    for f in rec.get("campi", []):
        if f.get("n") in DATI:   # the school's own list: one entry, its labels are state
            out.setdefault(f"{f['n']}|{f.get('k')}|dati", f)
            continue
        out["|".join(str(f.get(k, "")) for k in ("n", "k", "l", "v", "mod"))] = f
    for v in rec.get("voci") or []:
        out["voce|" + v["k"]] = v
    return out


def diff(old, new):
    """What changed between two records of one page: structure (fields added, gone, changed) and state."""
    a, b = field_ids(old), field_ids(new)
    (fa, sa), (fb, sb) = impronte(old), impronte(new)
    out = {}
    if fa != fb:
        out["struttura"] = {
            "nuovi": sorted(k for k in b if k not in a),
            "spariti": sorted(k for k in a if k not in b),
            "cambiati": sorted(k for k in a if k in b and not k.endswith("|dati") and any(a[k].get(x) != b[k].get(x) for x in ("req", "max", "opt", "tipo", "l"))),
        }
        az = lambda r: {"|".join([azione_t(x.get("t")), x.get("d") or "", x.get("path") or "", x.get("href") or ""])
                        for x in r.get("azioni", [])}
        out["struttura"]["azioniNuove"] = sorted(az(new) - az(old))
        out["struttura"]["azioniSparite"] = sorted(az(old) - az(new))
        if (old.get("statiVoce") or []) != (new.get("statiVoce") or []):
            out["struttura"]["statiVoce"] = [old.get("statiVoce"), new.get("statiVoce")]
        out["struttura"] = {k: v for k, v in out["struttura"].items() if v} or {"altro": "lists or headers"}
    if sa != sb:
        keys = ("on", "pieni", "len", "val", "x", "stato", "att")
        out["stato"] = sorted(k for k in b if k in a and any(a[k].get(x) != b[k].get(x) for x in keys))[:80]
    return out


def drift_report(pagine, old):
    rep = {}
    for p in pagine:
        if p["key"] not in old:
            rep[p["key"]] = "new page"
        else:
            d = diff(old[p["key"]], p)
            if d:
                rep[p["key"]] = d
    return rep


def drift_record(export, pagine, old, rep):
    """drift.json: what an import compared with the crawl before it (SUE's "drift-checked")."""
    cambiate = [k for k, v in rep.items() if isinstance(v, dict) and v.get("struttura")]
    return {"export": export, "data": date.today().isoformat(),
            "confrontate": sum(1 for x in pagine if x["key"] in old), "nuove": sum(1 for x in pagine if x["key"] not in old),
            "strutturaCambiata": len(cambiate), "pagine": rep}


def cmd_import(args):
    path = Path(args[0]) if args else newest_export()
    raw, pagine = load_export(path)
    hits = private_hits(raw, private_terms())
    if hits:
        sys.exit(f"refused: {path.name} holds {len(hits)} private term(s); the crawl read something personal "
                 "(the header with the login name?). Fix crawl.js's OUT and crawl again.")
    old = stored()
    rep = drift_report(pagine, old)
    PAG.mkdir(parents=True, exist_ok=True)
    for p in pagine:
        p["fp"], p["statoFp"] = impronte(p)   # crawl.js's own fp is only the pane's summary
        (PAG / fname(p["key"])).write_text(json.dumps(p, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    rec = drift_record(path.name, pagine, old, rep)
    if rec["confrontate"]:
        # the imports before, summed up (no page list), newest first: a partial recrawl (a few forms)
        # must not hide the last full one from the scoreboard
        prima = json.loads((CAT / "drift.json").read_text()) if (CAT / "drift.json").exists() else {}
        storia = [{k: v for k, v in prima.items() if k not in ("pagine", "prima")}] if prima.get("confrontate") else []
        rec["prima"] = (storia + prima.get("prima", []))[:10]
        (CAT / "drift.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1) + "\n")
        print(f"imported {len(pagine)} pages from {path.name}; {len(rep)} new or changed (drift.json)")
    else:
        # only pages never stored before: nothing was compared, so the last drift check stands
        print(f"imported {len(pagine)} new pages from {path.name}; none was stored before, drift.json kept")


def cmd_drift(args):
    path = Path(args[0]) if args else newest_export()
    _, pagine = load_export(path)
    rep = drift_report(pagine, stored())
    if not rep:
        print(f"{len(pagine)} pages, all the same as stored")
    for k, v in rep.items():
        print(k, json.dumps(v, ensure_ascii=False)[:600])


# The guide that covers each page (materiale/guida-compilazione/), by key prefix. A voce counts as
# named when its page's docs give its key (BEN|001|2), the guide's own number (**1.2**), or most of
# its words in one paragraph: the guides paraphrase the portal's labels.
def gaps(recs=None):
    """Fields and voci with no dictionary entry, by page (copies are held to their first record)."""
    return dizionario.lacune(recs if recs is not None else stored())


def scelte_pagine(args):
    """The --pagina globs of a check, or None for every page."""
    pat = [args[i + 1] for i, a in enumerate(args) if a == "--pagina" and i + 1 < len(args)]
    if "--pagina" in args and not pat:
        sys.exit("--pagina wants a page key (a glob: curricolo/19*)")
    return pat or None


def nella_scelta(key, pat):
    """Is a key (a page, its copy #n or blank form #nuovo, a pop-up «page @ opener») one of the pages chosen?"""
    base = key.split(" @ ")[0].split("#")[0]
    return any(dizionario.glob(g, base) for g in pat)


def check_pagine(pat):
    """`check --pagina`: the page-scoped checks on the pages chosen, the questions and held items whole."""
    tutte = stored()
    recs = {k: r for k, r in tutte.items() if nella_scelta(k, pat)}
    if not recs:
        sys.exit(f"--pagina {' '.join(pat)}: no stored page matches")
    tabelle = {n: getattr(dizionario, n) for n in ("DIZIONARIO", "ALLEGATI", "SALVA", "VOCI_GUIDA", "NON_PROVABILI")}
    for n, t in tabelle.items():
        setattr(dizionario, n, {k: v for k, v in t.items() if nella_scelta(k, pat)})
    bad = 0
    try:
        letti = {k: v for k, v in allegati_letti(tutte).items() if nella_scelta(k, pat)}
        righe = (dizionario.allegati_errori(letti) + dizionario.non_provate_errori(recs) + atterraggi(recs)
                 + dizionario.errori(recs) + dizionario.lasciati_vuoti(recs))
    finally:
        for n, t in tabelle.items():
            setattr(dizionario, n, t)
    import domande
    import piano
    import attuale   # the current PTOF (attuale.json) and the guides' quotes of it, «c'è già»
    righe += (["domande: " + x for x in domande.errori()] + ["piano: " + x for x in piano.trattenuti_errori()]
              + ["attuale: " + x for x in attuale.errori_scuola()])
    for line in righe:
        print(line)
        bad += 1
    for key, miss in gaps(recs).items():
        bad += len(miss)
        print(f"\n{key}: {len(miss)} with no entry in the dictionary")
        for f in miss[:40]:
            print("  ", f.get("k", "voce"), "|", f.get("voce") or f.get("n", ""), "|", f.get("id", ""), "|", f.get("l", ""), "|", f.get("g", ""))
        if len(miss) > 40:
            print(f"   … {len(miss) - 40} more")
    print(f"\n{len(recs)} of {len(tutte)} pages checked ({', '.join(pat)}), {bad} gap(s)")
    sys.exit(1 if bad else 0)


def cmd_check(args):
    pat = scelte_pagine(args)
    if pat:
        check_pagine(pat)
    recs = stored()
    bad = 0
    for key, how, why in PAGINE:
        if key not in recs and why is None:
            print(f"not crawled: {key}  ({how})")
            bad += 1
    for line in aperture(recs) + menu_errori(recs) + dizionario.allegati_errori(allegati_letti(recs)) + dizionario.tagli() + dizionario.non_provate_errori(recs) + copie(recs) + nuovi(recs) + editori(recs) + atterraggi(recs) + dizionario.errori(recs) + dizionario.lasciati_vuoti(recs):
        print(line)
        bad += 1
    import domande   # every guide gap has its pre-flight question, every question its gap (domande/)
    for line in domande.errori():
        print("domande:", line)
        bad += 1
    import difetti   # the portal's known defects (difetti.py), each held to its evidence and its answer
    for line in difetti.errori():
        print(line)
        bad += 1
    import piano   # every held item of the plan on a page of the catalogue, with its kind, what and why
    for line in piano.trattenuti_errori():
        print("piano:", line)
        bad += 1
    import attuale   # the current PTOF (attuale.json) and the guides' quotes of it, «c'è già»
    for line in attuale.errori_scuola():
        print("attuale:", line)
        bad += 1
    for key, miss in gaps(recs).items():
        bad += len(miss)
        print(f"\n{key}: {len(miss)} with no entry in the school's dictionary (dizionario_scuola.json)")
        for f in miss[:40]:
            print("  ", f.get("k", "voce"), "|", f.get("voce") or f.get("n", ""), "|", f.get("id", ""), "|", f.get("l", ""), "|", f.get("g", ""))
        if len(miss) > 40:
            print(f"   … {len(miss) - 40} more")
    print(f"\n{len(recs)} pages stored, {bad} gap(s)")
    sys.exit(1 if bad else 0)


# Where each detail form lands (the URL path after /PTOF), read on 5 December 2026. An id of 0 is
# a new record (Aggiungi), never opened: the patterns want 1 or more, so a crawl that landed on a
# new record fails `check`. Menu pages are POSTed and all show /PTOF/index: they are told apart
# by their active menu link (`attivi`, read since the evening of 5 December 2026). STESSO_URL:
# forms whose URL does not carry the record, so a copy cannot be told from its first by URL.
ID = r"[1-9]\d*"
COD = r"[A-Z]{4}\d[A-Z0-9]{5}"   # a codice meccanografico, as the patterns below write it
ATTERRAGGI = {
    "curricolo/04/iniziativa": rf"/curricolo/dettaglio/curricolo/[A-Z]{{4}}\d[A-Z0-9]{{5}}/iniziativa/{ID}",
    "curricolo/04/obiettivo": r"/curricolo/dettaglio/curricolo/[A-Z]{4}\d[A-Z0-9]{5}/obiettivo/0[1-9]",
    "curricolo/04/obiettivo-mm": r"/curricolo/dettaglio/curricolo/[A-Z]{4}\d[A-Z0-9]{5}/obiettivo/0[1-9]",
    "curricolo/06/ampliamento": rf"/curricolo/dettaglio/ampliamento/{ID}",
    "curricolo/07/attivita": rf"/curricolo/dettaglioprecedente/pnsd/\d\d/{ID}/\d+/\d{{6}}",
    "curricolo/08/valutazioni": r"/curricolo/dettaglio/valutazioni/[A-Z]{2}",
    "curricolo/09/risorse-interne": r"/curricolo/dettaglio/09/risorseInterne",
    "curricolo/09/risorse-esterne": r"/curricolo/dettaglio/09/risorseEsterne",
    "curricolo/15/azione": rf"/curricolo/dettaglioprincipale/azioni-stem/[A-Z]{{4}}\d[A-Z0-9]{{5}}/ordine/-[A-Z]/azione/{ID}",
    "curricolo/16/modulo": rf"/curricolo/dettaglioprincipale/moduli-orientamento/[A-Z]{{4}}\d[A-Z0-9]{{5}}/ordine/-[A-Z]/modulo/{ID}",
    "modello-organizzativo/04/rete": rf"/modello-organizzativo/dettaglio/reti/{ID}",
    "modello-organizzativo/05/attivita": r"/modello-organizzativo/dettaglio/formazione-personale",
    "modello-organizzativo/06/attivita": r"/modello-organizzativo/dettaglio/formazione-ata",
    "scelte-strategiche/04/percorso": rf"/scelte-strategiche/dettaglio/percorsopdm/04/{ID}",
    "scelte-strategiche/04/attivita": rf"/scelte-strategiche/dettaglio/attivitapdm/04/{ID}/{ID}",
    "scelte-strategiche/05/area-NN": r"/scelte-strategiche/dettaglio/innovazione/05/NN/0",
    "scelte-strategiche/07/progetto": r"/scelte-strategiche/dettaglio/pnrrProgetto/07",
    # the one new record read on purpose: a scheda attività exists only once saved, and opening its
    # id 0 writes nothing (checked on the voce's list after leaving it unsaved, 6 December 2026)
    "curricolo/scheda-attivita": r"/curricolo/dettaglio/attivita-voce/(09|16|17|19|20)/[A-Z]{3}/\d{3}/\d+/\d+/0",
    # the other blank forms, read on purpose on 6 December 2026 (NUOVI, and the three pages only a blank opens)
    "scelte-strategiche/05/area-05/percorso": r"/scelte-strategiche/dettaglio/innovazione/05/05/\d+/percorso",
    "scelte-strategiche/05/area-05/percorso-extracurricolare": r"/scelte-strategiche/dettaglio/innovazione/05/05/\d+/percorsoxc",
    "curricolo/18/percorso": r"/curricolo/dettaglio/percorsiFiliera/0",
    "scelte-strategiche/04/percorso#nuovo": r"/scelte-strategiche/dettaglio/percorsopdm/04/0",
    "scelte-strategiche/04/attivita#nuovo": rf"/scelte-strategiche/dettaglio/attivitapdm/04/{ID}/0",
    "modello-organizzativo/04/rete#nuovo": r"/modello-organizzativo/dettaglio/reti/0",
    "modello-organizzativo/05/attivita#nuovo": r"/modello-organizzativo/dettaglio/formazione-personale",
}
STESSO_URL = {"modello-organizzativo/05/attivita", "modello-organizzativo/06/attivita", "scelte-strategiche/07/progetto"}


def atterraggi(recs=None):
    """Records that did not land where their key says: a detail form off its URL pattern (or on a
    new record), a menu page whose active links do not name it, a copy on its first record's URL."""
    recs = recs if recs is not None else stored()
    out = []
    for key, r in recs.items():
        base, url = base_key(key), (r.get("url") or "").removeprefix("/PTOF")
        area = re.fullmatch(r"scelte-strategiche/05/area-(\d\d)", base)
        pat = (ATTERRAGGI["scelte-strategiche/05/area-NN"].replace("NN", area.group(1)) if area
               else ATTERRAGGI.get(key) or ATTERRAGGI.get(base))
        if pat:
            if r.get("origine") == "struttura":   # the generic structure writes a school's code CODICE
                pat = pat.replace(COD, f"(?:{COD}|CODICE)")
            if not re.fullmatch(pat, url):
                out.append(f"{key}: landed on {url}, not {pat}")
        elif base.count("/") == 1 or base == "home":
            if url not in ("/index", "/" + base, "/sceltaContesto/seleziona") or (
                    r.get("attivi") and base not in r["attivi"] and base.split("/")[0] not in ("home", "monitoraggio")):
                out.append(f"{key}: landed on {url}, active menu {r.get('attivi')}")
        else:
            out.append(f"{key}: no landing URL in ATTERRAGGI")
        if "#" in key and base not in STESSO_URL and base in recs and recs[base].get("url") == r.get("url"):
            out.append(f"{key}: the same URL as {base}: the first record was opened again")
    return out


def editori(recs=None):
    """Pages whose rich text editor now has a limit: the map says Summernote has none (limitChars
    and maxTextLength 0, 5 December 2026). Records crawled before crawl.js read it have no `editor`."""
    recs = recs if recs is not None else stored()
    return [f"{k}: the editor now has a limit ({r['editor']}); mappa-sidi.md says none: read the page, fix the map"
            for k, r in recs.items() if r.get("editor") and any(v for v in r["editor"].values() if v == v)]


# `ricostruisci`: the export read out of the pane as text (crawl.js catalogoTesto/catalogoParte),
# when the pane drops the download. The parts are in the Claude Code session transcript, which is
# where the tool results land; this rebuilds the file from there, so nobody retypes base64.
TRASCRITTI = Path.home() / ".claude" / "projects"
PARTE_RE = re.compile(r"SIDICAT ([0-9a-z]+) (\d+)/(\d+):([A-Za-z0-9+/=]+)")


def parti_testo(paths):
    """{export id: {i: base64}} and {id: n} from every tagged part in the given transcript files."""
    found, total = {}, {}
    for path in paths:
        for line in Path(path).read_text(errors="replace").splitlines():
            if "SIDICAT " not in line:
                continue
            for m in PARTE_RE.finditer(line.replace("\\n", "")):
                eid, i, n, data = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)
                found.setdefault(eid, {})[i] = data
                total[eid] = n
    return found, total


def ricostruisci(paths):
    """(export id, the export's bytes) of the newest complete export in the transcripts; exits if none."""
    import base64
    import gzip
    found, total = parti_testo(paths)
    whole = [e for e in found if len(found[e]) == total[e]]
    if not whole:
        sys.exit("no complete export in " + ", ".join(p.name for p in paths) + ": "
                 + "; ".join(f"{e}: {len(found[e])} of {total[e]} parts" for e in found) if found else
                 "no SIDICAT parts found: in the pane, SIDI.allow('catalogo'); await SIDI.catalogoTesto(); "
                 "then SIDI.catalogoParte(i) for each part")
    eid = max(whole, key=lambda e: int(e, 36))   # the id is the time of the export
    return eid, gzip.decompress(base64.b64decode("".join(found[eid][i] for i in range(1, total[eid] + 1))))


def cmd_ricostruisci(args):
    paths = [Path(a) for a in args]
    if not paths:
        # the newest sessions on this computer, whatever the folder (a file of the parts works too)
        paths = sorted(TRASCRITTI.glob("*/*.jsonl"), key=lambda p: p.stat().st_mtime)[-3:]
    eid, raw = ricostruisci(paths)
    data = json.loads(raw)
    out = Path.home() / "Downloads" / f"sidi-catalogo-{date.today()}-testo-{eid}.json"
    out.write_bytes(raw)
    print(f"rebuilt {out} ({len(data['pagine'])} pages, gzip checksum ok): "
          f"python3 portale/catalogo.py drift {out}, then import {out}")


def nomi():
    """Page names from the map's headings: "### Inclusione (`curricolo/09`)"."""
    out = {"home": "Home", "home/gestione": "Gestisci piano", "home/storico-piano": "Storico piano",
           "curricolo/scheda-attivita": "Scheda attività (Lista attività)"}
    for m in re.finditer(r"^#{3,4} (?:\d+\. )?(.+?) \(`([a-z-]+/\d+)`\)", scuola.MAPPA.read_text(), re.M):
        out.setdefault(m.group(2), m.group(1))
    return out


def nome(key, names):
    if key in names:
        return names[key]
    parent = "/".join(key.split("/")[:2])
    return f"{names.get(parent, parent)}: {key.split('/', 2)[-1]}" if parent != key else key


def scoreboard(recs):
    g, names = gaps(recs), nomi()
    rows, tot = [], {"campi": 0, "req": 0, "max": 0, "hid": 0, "voci": 0, "gap": 0}
    for key, how, why in PAGINE:
        r = recs.get(key)
        if not r:
            rows.append(f"| `{key}` | {nome(key, names)}: {'not crawled, ' + why if why else '**not crawled yet**'} | | | | | | | |")
            continue
        c = r.get("campi", [])
        n = dict(campi=len(c), req=sum(1 for f in c if f.get("req")), max=sum(1 for f in c if f.get("max")),
                 hid=sum(1 for f in c if f.get("vis") is False), voci=len(r.get("voci") or []), gap=len(g.get(key, [])))
        for k in tot:
            tot[k] += n[k]
        rows.append(f"| `{key}` | {nome(key, names)} | {n['campi']} | {n['req']} | {n['max']} | {n['hid']} | "
                    f"{n['voci']} | {n['gap'] or ''} | `{r['fp']}` {r['crawled'][:10]} |")
    crawled = sum(1 for k, _, w in PAGINE if k in recs)
    todo = sum(1 for k, _, w in PAGINE if k not in recs and not w)
    links = len(aperture(recs))
    cp = copie(recs)
    stessi = len(COPIE) - len(cp)
    head_cp = (f"**{stessi} of {len(COPIE)} lists' second records** crawled and the same form as the first"
               + (f" ({len(cp)} not yet: `check` lists them)." if cp else "."))
    liberi = [f for k, r in recs.items() if "#" not in k for f in r.get("campi", [])
              if f.get("k") in ("textarea", "richtext") and not (f.get("max") or f.get("maxd"))]
    voci_lim = sum(1 for k, r in recs.items() if "#" not in k for v in r.get("voci") or [] if v.get("max"))
    ricchi = sum(1 for f in liberi if f.get("k") == "richtext")
    head_lim = (f"{len(liberi)} free-text boxes show no length limit in the page ({ricchi} rich text editors, whose "
                f"Summernote runs with no limit, and {len(liberi) - ricchi} plain boxes); the server may still have one. "
                f"{voci_lim} checklist voci have a limit read on their own text (Altro's Specificare).")
    head = [f"<!-- Generated by portale/catalogo.py count --write on {date.today()}; do not edit by hand. -->", "",
            f"**{crawled} of {len(PAGINE)} pages and forms crawled** "
            f"({sum(1 for _, _, w in PAGINE if w)} cannot be opened without creating a record"
            + (f"; **{todo} still to crawl**, read-only, in the pane" if todo else "") + "). "
            f"{tot['campi']} fields ({tot['req']} marked required, {tot['max']} with a length limit, "
            f"{tot['hid']} hidden now behind a choice or a closed block), {tot['voci']} checklist voci. "
            f"**{tot['gap']} with no entry in the dictionary; "
            + (f"{links} link(s) to a form not named in APERTURE.**" if links else "every link to a form named.**"), "",
            head_cp + " " + head_lim, "",
            dizionario_riga(recs), "",
            sue(recs, crawled), "",
            "| Page | Name | Fields | Req. | Limit | Hidden | Voci | Gaps | Fingerprint, crawled |",
            "|---|---|---:|---:|---:|---:|---:|---:|---|"]
    return "\n".join(head + rows)


def sue(recs, crawled):
    """The PTOF against SUE's yardstick (impresa-in-un-minuto, docs/coverage.md): its three claims and
    its five levels of completeness, measured from the catalogue, the bench and the last drift."""
    g, err = gaps(recs), dizionario.errori(recs)
    pagine = [k for k, _, w in PAGINE if k in recs]
    fillable = [k for k in pagine if not g.get(k) and not any(e.startswith(k + ":") or e.startswith(k + " ") for e in err)]
    nuove = sum(1 for _, _, w in PAGINE if w)
    rami = dizionario.rami_carica()
    provate = [k for k in pagine if rami.get(k)]
    fedeli = sum(1 for k in provate if rami[k].get("fedele"))
    aperture = [a for k in provate for a in dizionario.aperture_di(rami[k])]
    scelte = sum((rami[k].get("scelte") or 0) for k in provate) + sum(a.get("scelte") or 0 for a in aperture)
    tentativi = sum(rami[k].get("provate") or 0 for k in provate)
    cambiano = sum(1 for k in provate for n, _ in dizionario.nodi_pagina(rami[k]) if dizionario.effetto(n))
    salva = sum(1 for k in provate if (rami[k].get("salva") or {}).get("bottone"))
    salva_ap = sum(1 for a in aperture if (a.get("salva") or {}).get("bottone"))
    mai, _ = dizionario.non_provate(recs, rami)
    motivati = sum(len(v) for v in dizionario.NON_PROVABILI.values())
    regole = sum(len(v) for v in dizionario.SALVA.values())
    salva_err = dizionario.salva_errori(recs, rami)
    dr = json.loads((CAT / "drift.json").read_text()) if (CAT / "drift.json").exists() else {}
    drift = (f"the last crawl ({dr.get('data', '?')}) compared {dr['confrontate']} records with the one before: "
             f"{dr['strutturaCambiata']} changed in structure, {dr['nuove']} new" if "confrontate" in dr else "no drift recorded")
    piena = max([dr] + dr.get("prima", []), key=lambda x: x.get("confrontate", 0)) if "confrontate" in dr else {}
    if piena and piena is not dr:
        drift += (f"; the last full crawl ({piena.get('data', '?')}) compared {piena['confrontate']}: "
                  f"{piena['strutturaCambiata']} changed in structure, {piena['nuove']} new")
    allegati = sorted({k for k in pagine for a in recs[k].get("azioni", []) if re.search(r"allegat|copertina", a.get("t") or "", re.I)})
    letti = allegati_letti(recs)
    n_slot, stati, slot_err = sum(map(len, letti.values())), dizionario.allegati_conta(letti), dizionario.allegati_errori(letti)
    vuoti = len(rilettura(recs))
    import difetti
    import piano   # the plan's held items (SUE's `unmapped: true` refusals) and its new records
    held = piano.trattenuti()
    per_tipo = {t: [h for h in held if h["tipo"] == t] for t in piano.TIPI}
    tipi = ", ".join(f"{len(v)} {t} ({sum(h['quanti'] for h in v)})" for t, v in per_tipo.items() if v)
    nuovi_piano = [p for p in piano.ricette()[0] if p.get("nuovo") and not p.get("modale")]
    nuovi_banco = [k for k, *_ in NUOVI if rami.get(k)]
    rows = [
        "**Against SUE's yardstick** (impresa-in-un-minuto, `docs/coverage.md`). SUE fills its pratiche itself, on "
        "practice drafts; the PTOF has one real copy and the head teacher fills it, so its last two claims wait for the final check.",
        "",
        "| SUE's claim | Here | PTOF |",
        "|---|---|---|",
        f"| Mapped | page or form crawled | {crawled} of {len(PAGINE)}"
        + (f" ({nuove} open only as a new record, not read)" if nuove else "") + " |",
        f"| Fillable | every field and voce has a dictionary entry, no dictionary error | {len(fillable)} of {crawled} |",
        f"| Run on the portal | filled, then read back on the portal | not yet: the head teacher fills; `rilettura` has {vuoti} guide texts and picks still to read back |",
        f"| Drift-checked | crawled again, structure the same | {drift} |",
        "",
        "SUE's five levels:",
        "",
        f"1. **Every page and field in the dictionary**: {len(fillable)} of {len(PAGINE)} pages"
        + (f"; {nuove} open only as a new record and were not read" if nuove else "")
        + f". {len(MODELLI)} are blank forms read on the portal and left unsaved (the scheda attività, area 05's two "
        "percorsi, the filiera percorso); the scheda was read again once saved, the same form. "
        f"{len(nuovi_piano)} plan pages open a new record (a PdM percorso and its attività, a formazione attività, a rete): "
        f"each list's blank form was read the same way ({len(NUOVI)} in NUOVI), "
        f"{sum(1 for _, _, _, d in NUOVI if not d)} the same form as a saved record and "
        f"{sum(1 for _, _, _, d in NUOVI if d)} not (the PdM percorso: no Aggiornamento, no Aggiungi Attività until "
        "saved). The plan checks their steps against the blank form and the run's drift gate compares with its "
        f"fingerprint. {len(nuovi_banco)} of the {len(NUOVI)} blank forms are on the offline bench "
        f"({sum(1 for k in nuovi_banco if rami[k].get('fedele'))} faithful, "
        f"{sum(rami[k].get('provate') or 0 for k in nuovi_banco)} choices tried, their Salva rules in `SALVA`), and "
        "the plan's new records are rehearsed on them (`prova.py`).",
        f"2. **Every answer a case can give**: page side, {len(provate)} of {crawled} pages tried on the offline bench "
        f"({fedeli} copies faithful), {scelte} choices, {tentativi} tried with what they open, {cambiano} change something; "
        f"{len(aperture)} pop-ups and panels opened (`APERTURE` in banco.py), their choices tried too; "
        f"**{len(mai)} choices never tried without a reason** ({motivati} fields or pages never tried, each with why: "
        "`NON_PROVABILI`); "
        f"Salva pressed on {salva} pages and {salva_ap} pop-ups and panels, {regole} of its messages answered by a guide"
        + (f" (**{len(salva_err)} unanswered**: `check`)" if salva_err else "")
        + ". Server side: not seen (no save on the portal: text limits, Innovazione's Stato and Approfondimento). "
        f"Plan side: **{len(held)} things the guides ask are held** ({sum(h['quanti'] for h in held)} boxes, rows or "
        f"records; by kind: {tipi}), each in its module's `TRATTENUTI`, listed below.",
        f"3. **Attachments**: {len(allegati)} pages take an allegato or the copertina; **{n_slot} «Eventuale allegato» "
        f"slots on {len(letti)} pages, each with a state** in `ALLEGATI` ([dizionario.py](../dizionario.py)): "
        + ", ".join(f"{v} {dizionario.ALLEGATI_STATI[k]}" for k, v in stati.items() if v)
        + (f" (**{len(slot_err)} slot errors**: `check`)" if slot_err else "")
        + ". Read from the offline copies (`banco.py leggi`, [allegati.json](allegati.json)) and from each crawl. "
        "No upload tried, and the plan uploads nothing; the copertina is Gestisci piano's (pubblicazione.md).",
        f"4. **Drift check, repeated**: {drift}. Again at the final check.",
        "5. **Filled from blank, checked by someone who files it**: the head teacher fills; the final check reads it back "
        "(catalogue README, \"Final check\").",
        "",
        f"**Portal defects** ([difetti.md](difetti.md), from [difetti.py](../difetti.py), SUE's `defects.yaml`): "
        f"{len(difetti.DIFETTI)}, {sum(1 for x in difetti.DIFETTI if x['visto'] == difetti.PORTALE)} seen on the portal and "
        f"{sum(1 for x in difetti.DIFETTI if x['visto'] == difetti.COPIA)} on the offline copy; none reported to the Ministry. The report, in Italian and ready to send to "
        "the SIDI help desk (SUE's docs/defect-reports): [segnalazione-difetti-sidi.md](../../materiale/segnalazione-difetti-sidi.md).",
        "",
        "**Not yet tried, before their run** (what the claims and levels above don't show):",
        "",
        "- " + provati_offline(),
        "- " + mai_sul_portale(),
        "- " + limiti_server(recs),
        "",
        "Held by the plan (`python3 portale/piano conta`), the maintainer's calls first. Kinds: "
        + "; ".join(f"**{t}**, {why}" for t, why in piano.TIPI.items()) + ".",
        "",
        "| Kind | Page | What the guide asks | Why the plan can't | × |",
        "|---|---|---|---|---:|",
    ]
    ordine = {"assistenza": 0, "portale": 1, "mappa": 2}
    for h in sorted(held, key=lambda h: (ordine.get(h["tipo"], 3), h["chiave"])):
        cosa, perche = (str(x).replace("|", "\\|") for x in (h["cosa"], h["perche"]))
        rows.append(f"| {h['tipo']} | `{h['chiave']}` | {cosa} | {perche} | {h['quanti']} |")
    return "\n".join(rows)


# What the plan does that has never been done on the portal (only on the offline copies, or not even
# there), and where their run meets it first. One Salva was made on the portal in the maintainer's sessions (the
# eTwinning scheda, 6 December 2026), and nothing else: every page's own Salva is the "Run on the
# portal" claim above, so it is not repeated here.
MAI_SUL_PORTALE = [
    ("opening a saved new record again by its title (`ritrova`, `COMPILA.apriNuovo`)",
     "tested on the six lists' copies; on the portal first when a retry or a resumed run finds one; "
     "two rows of one title stop the run"),
    ("Genera PTOF", "its panel's Salva tried on Gestisci piano's offline copy only"),
    ("«Scarica Anteprima»", "never downloaded: file name and type unknown; `pdf_check.py anteprima` takes "
     "a PDF or a zip's largest PDF, and «no file» has them open it themselves"),
    ("Pubblica", "by design: only after their «sì», with the preview read first"),
    ("the plugin in Cowork on SIDI", "its scripts have run in the Code tab's browser pane only; "
     "the maintainer's first look, `skills/cowork-test`, has no recorded run"),
]


def mai_sul_portale():
    return ("**Never done on the portal** (`MAI_SUL_PORTALE` in catalogo.py), each met first in their run: "
            + "; ".join(f"{cosa} ({come})" for cosa, come in MAI_SUL_PORTALE) + ".")


def provati_offline():
    """The last full offline rehearsal of each made-up answer set (prova.py writes catalogo/prova.json):
    pages passing, and the plan's steps it left out, by why and on how many pages."""
    f = CAT / "prova.json"
    if not f.exists():
        return "**Steps never rehearsed offline**: no full rehearsal recorded (`prova.py --inventate`, `--non-so`)."
    import domande as dm
    import piano
    import prova
    out = []
    for m, r in sorted(json.loads(f.read_text()).items()):
        p, _ = piano.genera(dm.inventate() if m == "inventate" else {})
        vecchio = "" if prova.impronta_piano(p) == r.get("piano") else \
            " (**the plan has changed since**: rerun it)"
        fuori = sum(r.get("nonprovati", {}).values())
        perche = ", ".join(f"{n} {prova.NONPROVATI.get(k, k)} ({len(r['dove'].get(k, {}))} pages)"
                           for k, n in sorted(r.get("nonprovati", {}).items()) if n)
        out.append(f"`--{m}` on {r['provato']}{vecchio}: {r['passano']} of {r['pagine']} pages pass, "
                   f"{r['saltati']} skipped; of {r['passi']} steps, **{fuori} left out**" + (f": {perche}" if perche else ""))
    return ("**Steps never rehearsed offline** (`prova.py`, [prova.json](prova.json); the run's read-back "
            "checks them on the portal): " + "; ".join(out) + ".")


def limiti_server(recs):
    """The plan's texts in boxes with no limit in the page, against what the portal already holds: the
    server's own limit is unknown until a save (no text has been saved there in the maintainer's sessions)."""
    import domande as dm
    import piano
    p, _ = piano.genera(dm.inventate())
    salvati = {}   # (page, n / l / id) -> the longest text the crawls read there, over every record
    piu_lungo = (0, "")
    for k, r in recs.items():
        for c in r.get("campi", []):
            L = c.get("len") if isinstance(c.get("len"), int) else 0
            for a in ("n", "l", "id"):
                if c.get(a):
                    chiave = (k.split("#")[0], a, c[a])
                    salvati[chiave] = max(salvati.get(chiave, 0), L)
            if L > piu_lungo[0]:
                piu_lungo = (L, f"`{k}` {c.get('n') or c.get('l')}")
    limitati = {(k.split("#")[0], a, c[a]) for k, r in recs.items() for c in r.get("campi", [])
                if c.get("max") or c.get("maxd") for a in ("n", "l", "id") if c.get(a)}
    testi, oltre, mai = [], 0, 0
    for e in p["pagine"]:
        pag = (e.get("forma") or e["chiave"]).split("#")[0]
        for s in e["passi"]:
            v, campo = s.get("valore"), s.get("campo")
            if s.get("fa") not in ("testo", "html") or not isinstance(v, str) or not isinstance(campo, dict):
                continue
            chiave = next(((pag, a, campo[a]) for a in ("n", "id", "l") if campo.get(a)), None)
            if chiave in limitati:
                continue   # held to the page's own limit by the dictionary
            L = len(re.sub(r"<[^>]+>", "", v))
            testi.append(L)
            prima = salvati.get(chiave, 0)
            oltre += L > prima
            mai += prima == 0
    if not testi:
        return "**Text limits**: no plan text in a box without a limit."
    return (f"**The server's text limits** (unknown until a save; the read-back after each Salva shows a cut): "
            f"{len(testi)} plan texts (made-up answers) go in boxes with no limit in the page, the longest "
            f"{max(testi):,} characters; the longest text the portal already holds is {piu_lungo[0]:,} ({piu_lungo[1]}). "
            f"{oltre} are longer than any text the crawls read in their own box, {mai} of them in a box where they "
            "read none (a blank form, such as the new scheda attività, or a box empty on every record read).")


def dizionario_riga(recs):
    """The dictionary in one line: entries, fields and voci by kind, guide texts measured, errors."""
    n = dizionario.conta(recs)
    voci = sum(1 for k in dizionario.VOCI_GUIDA if k in recs)
    entries = sum(len(v) for v in dizionario.DIZIONARIO.values())
    misurati = sum(len(dizionario.testi_di(e)) for v in dizionario.DIZIONARIO.values() for e in v if e["testi"])
    err = dizionario.errori(recs)
    return (f"**Dictionary** ([dizionario.py](../dizionario.py)): {entries} entries on {len(dizionario.DIZIONARIO)} pages. "
            f"Fields and voci by what goes in them (repeated rows counted each): {n['testo']} a guide text, "
            f"{n['spunta']} ticks the guide gives, {n['sua']} the head teacher's facts, {n['lascia']} leave as they are, "
            f"{n['portale']} the portal's. {misurati} guide texts measured against their field's limit; "
            f"the voci named or numbered in {voci} guides held to their pages. "
            + (f"**{len(err)} dictionary error(s)**: `check` lists them." if err else "No dictionary errors."))


def cmd_count(args):
    s = scoreboard(stored())
    if "--write" not in args:
        print(s)
        return
    readme = CAT / "README.md"
    a, b = "<!-- scoreboard -->", "<!-- /scoreboard -->"
    text = readme.read_text()
    if a not in text:
        sys.exit(f"{readme}: no {a} … {b} markers")
    pre, rest = text.split(a, 1)
    readme.write_text(pre + a + "\n" + s + "\n" + b + rest.split(b, 1)[1])
    (CAT / "scelte.md").write_text(dizionario.scelte_md(stored(), date.today().isoformat()))
    print(f"wrote the scoreboard into {readme.relative_to(REPO)} and the choices into portale/catalogo/scelte.md")


def cmd_impronte(_):
    """Recompute every stored page's fp and statoFp after impronte() changes; reads nothing new."""
    n = 0
    for f in sorted(PAG.glob("*.json")):
        p = json.loads(f.read_text())
        fp = impronte(p)
        if (p.get("fp"), p.get("statoFp")) != fp:
            p["fp"], p["statoFp"] = fp
            f.write_text(json.dumps(p, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
            n += 1
    print(f"{n} stored page(s) given new fingerprints")


def cmd_pagine(_):
    for key, how, why in PAGINE:
        print(f"{key:40} {('NOT CRAWLED: ' + why) if why else how}")


# Lengths a server or database cuts a text to (VARCHAR sizes): a rich text box has no limit in the
# page (Summernote runs with 0), so a cut shows only as a text ending at one of these.
TAGLI = {255, 256, 500, 512, 1000, 1024, 2000, 2048, 4000, 4096, 8000}


# Records of an empty new form, kept as a template: they never hold the school's values, so the
# read-back of what is saved in them happens record by record in their run (COMPILA.rileggi)
MODELLI = {"curricolo/scheda-attivita": "a new scheda (id 0); each saved scheda is read back in the run",
           "scelte-strategiche/05/area-05/percorso": "a blank percorso curricolare: the guide leaves the area empty",
           "scelte-strategiche/05/area-05/percorso-extracurricolare": "a blank percorso extracurricolare: as above",
           "curricolo/18/percorso": "a blank filiera percorso: secondo ciclo, does not apply"}


def rilettura(recs):
    """What the stored pages show of the guides' texts and picks: lines, empty = all read back."""
    out = []
    for key, rec in recs.items():
        if "#" in key or key in MODELLI:
            continue
        campi = rec.get("campi", [])
        vuoti = {}
        for f in campi:
            e = dizionario.entry_for(key, f)
            if not e:
                continue
            nome = f"{key} «{f.get('l') or f.get('n')}»"
            if e["fa"] == dizionario.TESTO and f.get("k") in ("text", "textarea", "richtext"):
                n, lim = f.get("len") or 0, dizionario.limite(f)
                if not n and f.get("vis") is not False:
                    vuoti.setdefault(id(e), [e, 0])[1] += 1
                elif lim and n >= lim * (f.get("x") or 1):
                    out.append(f"{nome}: {n} characters, full to its limit of {lim}: was the guide's text cut?")
                elif n in TAGLI:
                    out.append(f"{nome}: {n} characters, a length a server cut leaves: compare with the guide")
        for e, n in vuoti.values():
            out.append(f"{key} «{e['campo']}»: {'empty' if n == 1 else f'{n} boxes empty'}, the guide gives a text ({e['fonte']})")
        # A grid's rows are one record each (Spazi e infrastrutture): every row the guide names must
        # read back with one of the answers it gives there. A list form's picks differ per record,
        # and the crawl reads one record, so those are left to the Genera PDF read.
        for e in dizionario.DIZIONARIO.get(key, []):
            if not isinstance(e["scelte"], tuple) or e["scelte"][0] != "griglia":
                continue
            per_riga = {}
            for nome, riga in dizionario.scelte_guida(e):
                per_riga.setdefault(riga, set()).add(nome)
            for riga, nomi in per_riga.items():
                fs = [f for f in campi if f.get("righe") and any(dizionario.somiglia(riga, r) for r in f["righe"])]
                if fs and not any(f.get("on") and any(dizionario.somiglia(n, x) for n in nomi for x in (f.get("l"), f.get("v")))
                                  for f in fs):
                    out.append(f"{key} «{riga[:50]}»: the guide gives {' / '.join(sorted(nomi))}, not ticked here")
    return out


def cmd_rilettura(_):
    out = rilettura(stored())
    print("\n".join(out) if out else "every guide text and pick reads back")
    print(f"{len(out)} to look at (on a page the head teacher has not filled yet, all of its boxes show here)")


def main(argv):
    cmds = {"rilettura": cmd_rilettura, "import": cmd_import, "drift": cmd_drift, "check": cmd_check, "count": cmd_count, "pagine": cmd_pagine,
            "impronte": cmd_impronte, "ricostruisci": cmd_ricostruisci}
    if not argv or argv[0] not in cmds:
        sys.exit(__doc__)
    cmds[argv[0]](argv[1:])


if __name__ == "__main__":
    main(sys.argv[1:])
