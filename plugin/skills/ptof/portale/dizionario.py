#!/usr/bin/env python3
"""The dictionary of the SIDI PTOF portal: for every field and voce the crawl read, what goes in it
and where that is written down.

impresa-in-un-minuto's dictionary (`dictionary/fnsuap.yaml`) gives every box of every section an
entry, and its generator refuses a section with a box it doesn't know. This is the same idea for a
portal the head teacher fills themselves: an entry doesn't hold a value, it says which kind of answer the box
takes and points at the guide section (or the map) that gives it. `catalogo.py check` refuses a
crawled field with no entry, an entry that matches no field, a source heading that no longer exists,
a guide text longer than its field's limit, and a voce the guide numbers or names that the page does
not have.

Kinds (`fa`):
    testo    the guide gives the text to paste (its [..] parts are the head teacher's)
    spunta   the guide says what to tick or choose
    sua      a fact only the head teacher knows: the guide asks it inline ([..], A / B, "spunta solo se vero")
    lascia   leave it as it is on the portal; the guide or the map says so
    portale  read-only, filled by the Ministry (anagrafe, RAV, totals) or not shown to the user

An entry: E(campo, fa, fonte, nota, testi).
    campo  which fields it covers, first match wins within a page: a glob on the field's name
           (`*` is the only wildcard), or `id:`, `l:` (label), `g:` (group heading) and `voce:`
           (a voce key, `BEN|001|2|1`) globs. Labels and headings are compared folded. No catch-all
           (`*`, `l:*`, `g:*`): a field the Ministry adds must show up as a gap.
    fonte  `file.md#heading words`: a guide in materiale/guida-compilazione, or mappa-sidi.md or
           portale/*.md; the words must be in one of the file's headings (folded), and the section
           runs to the next heading of the same or a higher level. No `#`: the whole file.
    testi  for a `testo` field with a length limit (required there): how to find the texts the
           guide gives for it inside the fonte section: "quote" (each blockquote), "code" (each
           backticked text) or a regex whose first group that matched is the text (a list: all
           of them). Each must fit the field's limit, and at least one must be found.

    python3 portale/dizionario.py [PAGE]    every field of the stored pages with its entry
"""

import json
import re
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
import scuola  # noqa: E402  (the engine's, wherever this school's dictionary sits)
GUIDE = scuola.GUIDE

TESTO, SPUNTA, SUA, LASCIA, PORTALE = "testo", "spunta", "sua", "lascia", "portale"
FA = (TESTO, SPUNTA, SUA, LASCIA, PORTALE)


def fold(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def E(campo, fa, fonte, nota="", testi=None, scelte=None):
    return {"campo": campo, "fa": fa, "fonte": fonte, "nota": nota, "testi": testi, "scelte": scelte}


# Where a guide names the choices to make (`scelte` on an entry), found in its fonte section. Each
# name found must be a choice of the entry's fields on the page: a label, a dropdown option, a
# radio's code, or a grid's row. This is the SUE's branches.py for a portal the head teacher fills themselves.
def RIGA(etichetta, *salta):
    """Table rows whose first cell starts with etichetta: the names in the row's last cell."""
    return ("riga", etichetta, salta)


def COLONNA(intestazione, *salta):
    """Tables with a column headed intestazione: the names in that column, plain text included."""
    return ("colonna", intestazione, salta)


def GRIGLIA(*salta):
    """A grid guide (| Voce | **PR** | …): each row's first cell must be a row of the page (the field's
    `righe`), and the names in its second cell a choice of that row."""
    return ("griglia", "", salta)


# The guide picks by row, number or pair (the obiettivi formativi, the RAV pairs, the 15 PNRR
# projects): rows that are numbered or the school's own data, not names the check can hold.
PER_RIGA = "per riga"

QUOTE, CODE = "quote", "code"

# The school's tables (its dizionario_scuola.json), empty for a school just discovered: read at the end
DIZIONARIO = {}

VOCI_GUIDA = {}   # the school's: pages whose guide numbers or names their voci (dizionario_scuola.json)

# The engine's defaults: boxes the portal fills itself, the same for every school (campi-del-portale.md,
# beside the engine: `motore:` in a fonte). A school's own entry for a box always comes first; these
# answer a school just discovered, which writes no entry for what nobody can fill.
_P = "motore:campi-del-portale.md#"
PREDEFINITI = {
    "scelte-strategiche/02": [E("textArea*", PORTALE, _P + "Priorità desunte dal RAV", "the RAV's pairs, read-only")],
    "scelte-strategiche/04/percorso": [
        E("codLivTag*", PORTALE, _P + "Dettaglio percorso", "hidden Tag menus, not shown"),
        E("l:", PORTALE, _P + "Dettaglio percorso", "the pair's priorità, read-only")],
    "scelte-strategiche/07/progetto": [
        E(c, PORTALE, _P + "Iniziative PNRR", "from the PNRR platform, read-only")
        for c in ("l:Titolo del progetto", "l:Titolo avviso*", "l:Descrizione del progetto", "l:Importo del finanziamento",
                  "l:Data*prevista")],
    "curricolo/03": [E("g:Quadro Orario*Dato estratto*", PORTALE, _P + "Insegnamenti e quadri orario", "from the anagrafe")],
    "curricolo/04/obiettivo": [E("g:Descrizione", PORTALE, _P + "Obiettivi di educazione civica", "the Ministry's text")],
    "curricolo/04/obiettivo-mm": [E("g:Descrizione", PORTALE, _P + "Obiettivi di educazione civica", "the Ministry's text")],
    "curricolo/06/ampliamento": [E("g:Priorità", PORTALE, _P + "Priorità nelle schede", "the pair's priorità, read-only")],
    "curricolo/scheda-attivita": [E("g:Priorità", PORTALE, _P + "Priorità nelle schede", "the pair's priorità, read-only")],
    "curricolo/07/attivita": [
        E(c, PORTALE, _P + "Attività PNSD del triennio precedente", "read-only")
        for c in ("titoloAttivita", "radioAzione", "radioTipoDestinatario", "desDestinatarioAltro",
                  "summernoteDesSintetica", "summernotePnsd")],
    "curricolo/09": [E("l:Analisi del contesto*", PORTALE, _P + "Inclusione", "imported from the RAV")],
    "curricolo/16/modulo": [E("id:numeroOreTotali", PORTALE, _P + "Moduli di orientamento", "the sum")],
    "home/gestione": [E("l:Motivazione della Revisione", PORTALE, _P + "Gestisci piano", "a disabled copy")],
}

STOP = set("della delle degli dello dell nella nelle negli con per tra fra anche come sono alla alle agli "
           "dalla dalle dagli una uno dei del che non piu".split())


# ---------------------------------------------------------------- matching

def glob(pat, s, folded=False):
    """`*` is the only wildcard; folded: compare accents, case and punctuation away."""
    if folded:
        pat, s = "*".join(fold(p) for p in pat.split("*")), fold(s)
    return re.fullmatch(".*".join(re.escape(p) for p in pat.split("*")), s or "", re.S) is not None


def matches(campo, item):
    """Does an entry's campo cover a field (a dict from `campi`) or a voce ({"voce": key, "l": label})?"""
    if campo.startswith("voce:"):
        return "voce" in item and glob(campo[5:], item["voce"])
    if "voce" in item:
        return False
    for pre, key, folded in (("id:", "id", False), ("l:", "l", True), ("g:", "g", True)):
        if campo.startswith(pre):
            return glob(campo[len(pre):], item.get(key) or "", folded)
    return glob(campo, item.get("n") or "")


def items(rec):
    return list(rec.get("campi", [])) + [{"voce": v["k"], "l": v["l"]} for v in rec.get("voci") or []]


def entry_for(key, item):
    """The school's entry for a field or voce, else the engine's default (PREDEFINITI), else None."""
    for tabella in (DIZIONARIO, PREDEFINITI):
        for e in tabella.get(key.split("#")[0], []):
            if matches(e["campo"], item):
                return e
    return None


def lacune(recs):
    """Fields and voci of stored pages (copies aside) with no entry, by page."""
    out = {}
    for key, rec in recs.items():
        if "#" in key:
            continue
        miss = [i for i in items(rec) if not entry_for(key, i)]
        if miss:
            out[key] = miss
    return out


# ---------------------------------------------------------------- sources and texts

def resolve(fonte):
    name = fonte.split("#")[0]
    if name.startswith("motore:"):   # the engine's own notes (PREDEFINITI), never a school's file
        p = HERE / name[len("motore:"):]
        return p if p.exists() else None
    for base in (GUIDE, scuola.RADICE):
        p = base / name
        if p.exists():
            return p
    return None


MARCA = re.compile(r"<!--q:[^>]*?-->")


def section(fonte):
    """The text of a fonte: its file's section under the heading with these words, or the whole file.
    None if the file or the heading is missing."""
    p = resolve(fonte)
    if not p:
        return None
    text = MARCA.sub("", p.read_text())   # the questions' markers (domande/) are not the guide's text
    if "#" not in fonte:
        return text
    want = fold(fonte.split("#", 1)[1])
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"(#+)\s", line)
        if m and want in fold(line):
            level, out = len(m.group(1)), []
            for nxt in lines[i + 1:]:
                n = re.match(r"(#+)\s", nxt)
                if n and len(n.group(1)) <= level:
                    break
                out.append(nxt)
            return "\n".join([line] + out)
    return None


def quotes(text):
    out, cur = [], []
    for line in text.splitlines() + [""]:
        s = line.strip()
        if s.startswith(">"):
            cur.append(s[1:].strip())
        elif cur:
            out.append(" ".join(x for x in cur if x))
            cur = []
    return [q for q in out if q]


def testi_di(e):
    """The texts a guide gives for an entry, from its fonte section."""
    sec = section(e["fonte"]) or ""
    t = e["testi"]
    if t == QUOTE:
        return quotes(sec)
    if t == CODE:
        return [" ".join(t.split()) for t in re.findall(r"`([^`]+)`", sec)]
    out = []
    for rx in ([t] if isinstance(t, str) else t):
        for m in re.finditer(rx, sec):
            out.append(next(g for g in m.groups() if g is not None))
    return out


def limite(f):
    m = f.get("max") or f.get("maxd")
    try:
        return int(m) if m else None
    except ValueError:
        return None


# ---------------------------------------------------------------- choices named in the guides

SCELTA_K = ("checkbox", "radio", "select")


def nome_scelta(f, campi):
    """A choice's own name: its label, except the «Altro» boxes the crawl reads wrong. An Altro box
    has a text box right after it, and either no label (Fondi's 999, Modalità di lavoro), a code
    99 / 999 (the rete's Ruolo, the PdM's checkBox*-99), or its group's heading for a label after
    the group's other boxes («Destinatari» as the last of the Destinatari)."""
    l = f.get("l") or ""
    i = next((i for i, c in enumerate(campi) if c is f), -1)
    nxt = campi[i + 1] if 0 <= i < len(campi) - 1 else {}
    testo_dopo = nxt.get("k") == "text" and (re.match(r"(altr[oa]|specificare)", fold(nxt.get("l")))
                                             or re.search(r"altro|99|descr", (nxt.get("n") or "") + (nxt.get("id") or ""), re.I))
    if not l:
        return "Altro" if testo_dopo else ""
    if str(f.get("v")) in ("99", "999") or (f.get("id") or "").endswith("-99"):
        return "Altro"
    if testo_dopo and fold(l) == fold((f.get("g") or "").replace("*", "")) and any(
            c.get("n") == f.get("n") and c.get("g") == f.get("g") and c.get("l") != l for c in campi[:i]):
        return "Altro"
    return l


def scelte_di(f, campi):
    """Every choice one crawled field offers, as (name, row): a box or radio is one (its rows, if it
    is a grid's, each), a dropdown one per option past the placeholder."""
    if f.get("k") == "select":
        return [(o, "") for o in (f.get("opt") or [])[1:]]
    nome = nome_scelta(f, campi)
    return [(nome, r) for r in f["righe"]] if f.get("righe") else [(nome, "")]


def nomi_di(f, campi):
    """The names a guide may use for a field's choices: labels, options, a radio's code (PR, NP)."""
    out = {n for n, _ in scelte_di(f, campi) if n}
    v = str(f.get("v") or "")
    if f.get("k") == "radio" and len(v) >= 2 and v.isalpha():
        out.add(v)
    return out


def nomi_cella(cell, piano=False):
    """Names a guide cell gives: **bold**, «quoted», each of [a / b / c]; with piano, the plain text
    when it has none of those."""
    out = re.findall(r"\*\*(.+?)\*\*", cell) + re.findall(r"«([^»]+)»", cell)
    for alt in re.findall(r"\[([^\]]+)\]", cell):
        if " / " in alt and ";" not in alt:
            out += alt.split(" / ")
    if not out and piano:
        out = [re.sub(r"[\[\]`*]", "", cell)]
    clean = []
    for n in out:
        n = re.split(r"\s+(?:→|\(|se |solo |oppure )|[,;]", n.strip(" .[]"))[0].strip(" .:")
        if n and n not in ("–", "-"):
            clean.append(n)
    return clean


def righe_tabella(sec):
    """The guide's markdown tables as lists of cells, header row first, separator rows dropped."""
    tabs, cur = [], []
    for line in sec.splitlines() + [""]:
        s = line.strip()
        if s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if not all(set(c) <= set("-: ") for c in cells):
                cur.append(cells)
        elif cur:
            tabs.append(cur)
            cur = []
    return tabs


def scelte_guida(e):
    """[(name, row)] the guide names for an entry's `scelte`: row is the grid row it names, or ""."""
    sec = section(e["fonte"]) or ""
    out = []
    for spec in ([] if e["scelte"] in (None, PER_RIGA) else e["scelte"] if isinstance(e["scelte"], list) else [e["scelte"]]):
        if isinstance(spec, str):
            out += [(next(g for g in m.groups() if g is not None).strip(), "") for m in re.finditer(spec, sec, re.M)]
            continue
        modo, testa, salta = spec
        salta = {fold(x) for x in salta}
        for tab in righe_tabella(sec):
            if modo == "riga":
                for cells in tab:
                    if len(cells) > 1 and fold(cells[0].replace("*", "")).startswith(fold(testa)):
                        out += [(n, "") for n in nomi_cella(cells[-1])]
            elif modo == "colonna":
                col = next((i for i, c in enumerate(tab[0]) if fold(c).startswith(fold(testa))), None)
                if col is not None:
                    out += [(n, "") for cells in tab[1:] if col < len(cells) for n in nomi_cella(cells[col], piano=True)]
            elif modo == "griglia" and len(tab[0]) > 1 and fold(tab[0][0]) == "voce":
                # «Le altre» is every row the table does not name: the head teacher answers them, nothing to hold
                out += [(n, cells[0].replace("*", "")) for cells in tab[1:] if len(cells) > 1
                        and not fold(cells[0]).startswith("le altre") for n in nomi_cella(cells[1])]
        out = [(n, r) for n, r in out if fold(n) not in salta and fold(r) not in salta]
    return out


def somiglia(nome, scelta):
    """A guide's name for a choice is that choice: the same words, a cut-off label, or most words."""
    a, b = fold(nome), fold(scelta)
    if not a or not b:
        return False
    head = fold(re.split(r"[:→]", nome)[0])
    return a == b or head == b or (len(a) >= 4 and a in b) or (len(b) >= 12 and b in a) or (len(a) >= 8 and simile(nome, scelta))


def scelte_errori(key, e, campi, tutti):
    """What is wrong with the choices an entry's guide names (empty = each is a choice on the page).
    campi: the entry's fields; tutti: the page's, for the Altro boxes' neighbours."""
    where = f"{key} «{e['campo']}»"
    if e["scelte"] == PER_RIGA:
        return []
    import catalogo
    fs = [f for f in campi if f.get("k") in SCELTA_K]
    trovate = scelte_guida(e)
    if not trovate:
        return [f"{where}: `scelte` finds no choice in {e['fonte']}"]
    if fs and all(f.get("n") in catalogo.DATI_OPZIONI and not f.get("opt") for f in fs):
        return []   # a pop-up's select whose options are state, none on a generic page: the run reads it back
    out = []
    nomi = set().union(*(nomi_di(f, tutti) for f in fs)) if fs else set()
    for nome, riga in trovate:
        if riga:
            della = [f for f in fs if any(somiglia(riga, r) for r in f.get("righe") or [])]
            if not della:
                out.append(f"{where}: the guide names the row «{riga[:50]}», no row of the page has that name")
                continue
            if not any(somiglia(nome, n) for f in della for n in nomi_di(f, tutti)):
                out.append(f"{where}: «{nome}» for the row «{riga[:40]}» is not a choice of that row")
        elif not any(somiglia(nome, n) for n in nomi):
            out.append(f"{where}: the guide picks «{nome[:60]}», not a choice on the page ({', '.join(sorted(nomi))[:120]})")
        else:
            for f in fs:
                opts = [o for o in (f.get("opt") or [])[1:] if somiglia(nome, o)]
                if len(opts) > 1 and not any(fold(o) == fold(nome) for o in opts):
                    out.append(f"{where}: the guide's «{nome[:50]}» fits {len(opts)} options of the menu "
                               f"({' / '.join(o[:40] for o in opts)}): name the one")
    return out


def vuole_scelte(e, campi, tutti):
    """A tick-or-choose entry must say which choices its guide names when its fields offer named
    choices: a dropdown, a radio, a labelled box (not a voce, not the school's own lists)."""
    if e["fa"] != SPUNTA or e["campo"].startswith("voce:") or e["scelte"] is not None:
        return False
    import catalogo
    return any(f.get("k") in SCELTA_K and (f.get("n") or "") not in catalogo.DATI | catalogo.RIGHE_DATI
               and any(n for n, _ in scelte_di(f, tutti)) for f in campi)


# ---------------------------------------------------------------- voci named in the guides

def words(s):
    """Content words, cut to six letters so «formalizzati» meets «formalizzazione»."""
    return {w[:6] for w in fold(s).split() if len(w) >= 4 and w not in STOP}


def simile(title, label):
    """Most of a guide's voce title is in the page's label (an acronym title, «PEI», whole)."""
    w = words(title) or set(fold(title).split())
    lab = words(label) | set(fold(label).split())
    return bool(w) and len(w & lab) >= 0.6 * len(w)


def voci_nominate(key, rec):
    """Problems with the voci a page's guide numbers or names (empty = all exist and agree)."""
    fonte, stile = VOCI_GUIDA[key]
    sec = section(fonte)
    if sec is None:
        return [f"{key}: VOCI_GUIDA source {fonte} not found"]
    voci = rec.get("voci") or []
    per_gruppo = {}
    for v in voci:
        per_gruppo.setdefault(int(v["k"].split("|")[1]), []).append(v)
    out = []
    if stile == "num":
        for m in re.finditer(r"\*\*(\d+)\.(\d+)\s+([^*]+?)\*\*", sec):
            g, n, title = int(m.group(1)), int(m.group(2)), m.group(3).strip(" .·")
            grp = per_gruppo.get(g, [])
            if n > len(grp):
                out.append(f"{key}: {fonte} names voce {g}.{n} «{title[:50]}», the page's group {g} has {len(grp)}")
            elif not simile(title, grp[n - 1]["l"]):
                out.append(f"{key}: {fonte} voce {g}.{n} «{title[:50]}» is «{grp[n - 1]['l'][:60]}» on the page")
    elif stile == "itz":
        keys = {int(v["k"].split("|")[2]) for v in voci}
        for line in sec.splitlines():
            if line.startswith("#"):
                for n in re.findall(r"ITZ (\d+)", line):
                    if int(n) not in keys:
                        out.append(f"{key}: {fonte} heading names ITZ {n}, not on the page")
    elif stile == "voce":
        for m in re.finditer(r"^#+ Voce (\d+)\. ([^·\n]+)", sec, re.M):
            n, title = int(m.group(1)), m.group(2).strip()
            if n > len(voci) or not simile(title, voci[n - 1]["l"]) and fold(title) not in fold(voci[n - 1]["l"]):
                out.append(f"{key}: {fonte} names Voce {n} «{title}», not the page's voce {n}")
    elif stile == "tabella":
        for line in sec.splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) < 3 or not line.startswith("|") or set(cells[0]) <= set("-: ") or cells[1] == "Voce":
                continue
            for name in cells[1].split("·"):
                name = name.replace("**", "").strip()
                if name and not any(simile(name, v["l"]) for v in voci):
                    out.append(f"{key}: {fonte} names the voce «{name}», no voce on the page has those words")
    return out


# ---------------------------------------------------------------- the checks

def vuoto_obbligatorio(f):
    """A box the portal marks required that holds nothing today (the crawl's counts: no text, no choice)."""
    return bool(f.get("req")) and f.get("k") not in ("checkbox", "radio", "hidden", "file") \
        and not f.get("pieni") and not f.get("len") and not f.get("val")


def lasciati_vuoti(recs):
    """A required box empty today that the dictionary leaves (`lascia`) must say why, in its `nota`:
    leaving it means the page's Salva may refuse, or the PTOF prints the gap (bozza.py lists the rest,
    each a box to write or to ask). The generic structure (`origine: struttura`) says nothing of what a
    school has: its pages are left out until the school's own crawl replaces them."""
    out = []
    for key, rec in recs.items():
        if rec.get("origine") == "struttura":
            continue
        for f in rec.get("campi", []):
            if not vuoto_obbligatorio(f) or f.get("vis") is False:   # hidden: bozza.py doesn't list it either
                continue
            e = entry_for(key, f)
            if e and e["fa"] == "lascia" and not (e.get("nota") or "").strip():
                out.append(f"{key}: «{f.get('l') or f.get('n')}» ({f.get('n') or f.get('id')}) is required and empty today; "
                           f"its entry «{e['campo']}» leaves it with no «nota» saying why")
    return out


def errori(recs):
    """Everything wrong with the dictionary against the stored pages, as lines (empty = clean)."""
    out = []
    usati = set()
    for key, rec in recs.items():
        if "#" in key:
            continue
        for it in items(rec):
            e = entry_for(key, it)
            if e:
                usati.add(id(e))
    for key, entries in DIZIONARIO.items():
        rec = recs.get(key)
        if rec is None:
            out.append(f"{key}: in the dictionary but not a stored page")
            continue
        for e in entries:
            where = f"{key} «{e['campo']}»"
            if e["campo"].split(":")[-1].strip("*") == "" and e["campo"] not in ("l:", "g:"):
                out.append(f"{where}: a catch-all would hide a field the Ministry adds")
            if e["fa"] not in FA:
                out.append(f"{where}: kind {e['fa']!r} is not one of {', '.join(FA)}")
            if section(e["fonte"]) is None:
                out.append(f"{where}: source {e['fonte']} not found (file or heading)")
            if id(e) not in usati:
                out.append(f"{where}: matches no field (or an earlier entry takes them all)")
                continue
            campi = [f for f in rec.get("campi", []) if entry_for(key, f) is e]
            limiti = sorted({limite(f) for f in campi if limite(f)})
            if e["fa"] == TESTO and limiti and not e["testi"]:
                out.append(f"{where}: a guide text for a field with a limit ({limiti[0]}) needs `testi` to measure it")
            if e["testi"]:
                if e["fa"] != TESTO:
                    out.append(f"{where}: `testi` on a {e['fa']} entry")
                tx = testi_di(e)
                if not tx:
                    out.append(f"{where}: `testi` finds no text in {e['fonte']}")
                for t in tx:
                    if limiti and len(t) > limiti[0]:
                        out.append(f"{where}: a guide text of {len(t)} characters, the field holds {limiti[0]}: «{t[:60]}…»")
            if vuole_scelte(e, campi, rec.get("campi", [])):
                out.append(f"{where}: a {e['fa']} entry over named choices needs `scelte` (or PER_RIGA) to hold the guide's picks")
            if e["scelte"] is not None:
                out += scelte_errori(key, e, campi, rec.get("campi", []))
    for key, entries in PREDEFINITI.items():   # the engine's: held to their kind and source, not to a school's pages
        for e in entries:
            if e["fa"] != PORTALE or not e["fonte"].startswith("motore:") or section(e["fonte"]) is None:
                out.append(f"PREDEFINITI {key} «{e['campo']}»: a default is kind portale with a motore: source that exists")
    for key in VOCI_GUIDA:
        if key in recs:
            out += voci_nominate(key, recs[key])
    out += salva_errori(recs)
    return out


def tagli(rami=None):
    """The bench's cuts (rami.json `poiTroncato`): a choice with more under it than banco.py's FIGLI.
    `catalogo.py check` fails on one, as SUE's branches page counts a section cut at crawl.js's limit."""
    out = []
    for k, r in (rami_carica() if rami is None else rami).items():
        for n, _ in nodi_pagina(r):
            if n.get("poiTroncato"):
                out.append(f"{k}: the bench tried {len(n.get('poi', []))} of {n['poiTroncato']} choices under "
                           f"{nome_nodo(n)} (rami.json poiTroncato): raise FIGLI in banco.py and try the page again")
    return out


def conta(recs):
    """How many fields and voci each kind covers (copies aside)."""
    n = {k: 0 for k in FA}
    for key, rec in recs.items():
        if "#" in key:
            continue
        for it in items(rec):
            e = entry_for(key, it)
            if e:
                n[e["fa"]] += it.get("x", 1) if "voce" not in it else 1
    return n


# ---------------------------------------------------------------- every choice (the SUE's branches.md)

STATI = (
    ("nominata", "a guide names it: the head teacher picks it where the guide says"),
    ("non nominata", "in a field whose guide names its picks, not one of them: it stays as it is"),
    ("per riga", "the guide picks by row, number or pair (obiettivi, RAV pairs, PNRR projects, a grid's rows)"),
    ("sua", "a fact only the head teacher knows; the guide asks it inline"),
    ("lascia", "left as it is on purpose"),
    ("portale", "read-only, or the portal's own"),
    ("nessuna voce", "no dictionary entry: a gap (`check` fails)"),
)


def scelte_pagina(key, rec):
    """Every choice of a page as dicts: field, name, row, how many (merged rows), state, js, blk."""
    out = []
    tutti = rec.get("campi", [])
    for f in tutti:
        if f.get("k") not in SCELTA_K:
            continue
        e = entry_for(key, f)
        guida = scelte_guida(e) if e and e["scelte"] not in (None, PER_RIGA) else None
        sc = scelte_di(f, tutti)
        per = 1 if f.get("righe") or f.get("k") == "select" else f.get("x", 1)
        # the field's other choices: a guide name equal to one of them picks that one, not its neighbours
        pari = {fold(n) for n, _ in sc} | {fold(nome_scelta(c, tutti)) for c in tutti if c.get("n") and c.get("n") == f.get("n")}
        for nome, riga in sc:
            if not e:
                stato = "nessuna voce"
            elif e["fa"] == SPUNTA and guida is not None:
                hit = any((fold(g) == fold(n) if fold(g) in pari else somiglia(g, n)) and (not gr or not riga or somiglia(gr, riga))
                          for g, gr in guida for n in ([nome] + ([f["v"]] if f.get("k") == "radio" and f.get("v") else [])))
                stato = "nominata" if hit else "non nominata"
            elif e["fa"] in (SPUNTA, TESTO):
                stato = "per riga"
            else:
                stato = e["fa"]
            out.append({"campo": f.get("n") or f.get("id") or "", "l": f.get("l") or "", "nome": nome, "riga": riga, "n": per, "stato": stato,
                        "js": bool(f.get("js")), "blk": bool(f.get("blk") or f.get("vis") is False)})
    return out


# What each choice did on the offline bench (banco.py writes catalogo/rami.json): SUE's tried branches.
CAMBI = (("mostra", "opens"), ("nasconde", "hides"), ("attiva", "switches on"), ("disattiva", "switches off"),
         ("nuove", "adds"), ("sparite", "removes"), ("cambia", "changes"))
FONT = re.compile(r"\.(woff2?|ttf|eot|otf)(\?|$)")   # the copy's icon fonts: not a request a choice makes
NOME_IN_VOCE = {"select": "its Stato menu", "textarea": "its text", "text": "its text box", "checkbox": "its tick"}


# Every «Eventuale allegato» slot, page by page in page order (catalogo.allegati_letti: read from the
# offline copies, or a crawl's own `allegati`), and what happens to it. SUE gives every slot of its
# attachments screen a state ("mapped, or named as the person's"); this is the PTOF's version. The plan
# uploads nothing, so a state says why that is right for this slot:
#   VUOTO   no file, and none is wanted: the guide's text goes in the box beside it, or nothing does;
#   RESTA   the school's file stays, and no guide changes what it documents;
#   CITATO  the school's file stays, and a guide's text names it: (guide#heading, a word it must hold);
#   VECCHIO the school's file stays, but its name dates it to an earlier school year: kept (the plan
#           uploads nothing), counted on the scoreboard so the maintainer and the head teacher see it;
#   TENUTO  a guide's change leaves the file out of date: a held item of the plan (piano TRATTENUTI).
# Each entry: (the file attached now, "" for none; its state; the guide section for CITATO, else why).
# `check` fails on a slot with no entry, an entry with no slot, a file name that changed (the school
# replaced it: read it again), a state that does not fit (a file under VUOTO), a CITATO section missing
# or without its word, a TENUTO the plan does not hold.
VUOTO, RESTA, CITATO, VECCHIO, TENUTO = "vuoto", "resta", "citato", "vecchio", "tenuto"
ALLEGATI_STATI = {VUOTO: "no file, none wanted", RESTA: "the school's file stays", CITATO: "stays, a guide's text names it",
                  VECCHIO: "stays, dated an earlier year", TENUTO: "out of date after a guide's change: held"}
ALLEGATI = {}   # the school's: every attachment slot and its state (dizionario_scuola.json)


def allegati_errori(letti):
    """Each slot read ({page: [file or ""]}, catalogo.allegati_letti) against ALLEGATI."""
    out = []
    for key in sorted(set(letti) | set(ALLEGATI)):
        slot, voci = letti.get(key, []), ALLEGATI.get(key, [])
        if not slot:
            out.append(f"allegati: {key} has entries in ALLEGATI but no slot was read")
            continue
        if len(voci) != len(slot):
            out.append(f"allegati: {key} has {len(slot)} slot(s), ALLEGATI gives {len(voci)}")
        for i, (f, voce) in enumerate(zip(slot, voci + [None] * len(slot)), 1):
            if voce is None:
                out.append(f"allegati: {key} slot {i} ({f or 'empty'}) has no entry")
                continue
            nome, stato, perche = voce
            where = f"allegati: {key} slot {i}"
            if nome != f:
                out.append(f"{where}: ALLEGATI says «{nome or 'empty'}», the page holds «{f or 'empty'}»: read it again")
            if stato not in ALLEGATI_STATI:
                out.append(f"{where}: state {stato!r} is not one of {', '.join(ALLEGATI_STATI)}")
            elif (stato == VUOTO) != (not nome):
                out.append(f"{where}: {stato} {'with' if nome else 'without'} a file")
            if stato == CITATO:
                fonte, parola = perche
                sec = section(fonte)
                if sec is None or fold(parola) not in fold(sec):
                    out.append(f"{where}: {fonte} not found or without «{parola}»")
            elif stato == TENUTO:
                import piano
                if not any(h["chiave"] == key and "allegat" in fold(h["cosa"]) for h in piano.trattenuti()):
                    out.append(f"{where}: {stato}, but the plan holds no allegato on {key} (TRATTENUTI)")
    return out


def allegati_conta(letti):
    """{state: slots} over the slots read that have an entry."""
    n = {s: 0 for s in ALLEGATI_STATI}
    for key, slot in letti.items():
        for voce in ALLEGATI.get(key, [])[:len(slot)]:
            if voce[1] in n:
                n[voce[1]] += 1
    return n


SALVA = {}   # the school's: each page's Salva refusals and the guide section that answers them


def salva_messaggi(key, sv):
    """The Salva messages of a page that need a guide's answer (see SALVA)."""
    if not sv or sv.get("disabilitato"):
        return []
    edit = {e["fa"] for e in DIZIONARIO.get(key.split(" @ ")[0].split("#")[0], [])} & {TESTO, SPUNTA, SUA}
    msgs = list(sv.get("oggi", [])) + (list(sv.get("obbligatori", [])) if edit else [])
    return sorted({m.rstrip("; ") for m in msgs if not m.startswith("Attenzione")})


def salva_errori(recs, rami=None):
    """SALVA against rami.json, for the pages in recs: every message answered, every answer needed
    and its section saying what it should."""
    rami = rami_carica() if rami is None else rami
    if rami:
        dove = [(pagina, key, sv) for pagina, r in sorted(rami.items()) for key, sv in salve(pagina, r)]
    else:   # a school with no bench of its own: the portal's own rules, the same for every school
        dove = [(key.split(" @ ")[0], key, sv) for key, sv in sorted(salva_del_portale().items())]
    if not dove:
        return []
    out = []
    dove_tutti = set()
    for pagina, key, sv in dove:
        if pagina not in recs:
            continue
        dove_tutti.add(key)
        msgs = salva_messaggi(key, sv)
        voci = SALVA.get(key, [])
        for m in msgs:
            if not any(fold(m).startswith(fold(inizio)) for inizio, _, _ in voci):
                out.append(f"{key}: Salva says «{m[:90]}» and the dictionary's `salva` has no guide answer for it")
        for inizio, fonte, parola in voci:
            if not any(fold(m).startswith(fold(inizio)) for m in msgs):
                out.append(f"{key}: SALVA «{inizio}» matches no Salva message in "
                           + ("rami.json" if rami else "the portal's rules (none while the guide only leaves the page)"))
            sec = section(fonte)
            if sec is None:
                out.append(f"{key}: SALVA «{inizio}»: {fonte} not found (file or heading)")
            elif fold(parola) not in fold(sec):
                out.append(f"{key}: SALVA «{inizio}»: {fonte} does not say «{parola}»")
    for key in SALVA:
        if key.split(" @ ")[0] in recs and key not in dove_tutti:
            out.append(f"{key}: in SALVA but no Salva of it was tried on the bench (rami.json)")
    return out


def salva_del_portale():
    """{page: {"obbligatori": [...]}}: what each page's own Salva refuses on the page emptied, as the
    engine's bench tried it: the portal's rules, the same for every school (struttura/_salva.json in the
    plugin, the bench's rami.json beside the engine in the source repository). What it refused on the
    source school's page as it stood (rami's «oggi») is that school's state, never used for another."""
    p = HERE / "struttura" / "_salva.json"
    if p.is_file():
        return json.loads(p.read_text())
    p = HERE / "catalogo" / "rami.json"
    if not p.is_file():
        return {}
    out = {}
    for pagina, r in json.loads(p.read_text()).items():
        for key, sv in salve(pagina, r):   # the page's Salva, and each pop-up's or panel's own
            msgs = [m for m in sv.get("obbligatori") or [] if not any(x in m for x in SALVA_DELLA_SCUOLA)]
            if msgs:
                out[key] = {"obbligatori": msgs}
    return out


# Messages the bench read on the source school's page emptied that depend on what that school has
# there, not on the portal's rules: an attachment still loaded under a text emptied
SALVA_DELLA_SCUOLA = ("contiene un allegato",)


def rami_carica():
    p = scuola.CATALOGO / "rami.json"
    return json.loads(p.read_text()) if p.exists() else {}


def nodi(rami):
    """Every tried choice of a page, with its depth (1, then 2, 3 … under a choice that opened boxes)."""
    def giu(lista, d):
        for n in lista:
            yield n, d
            yield from giu(n.get("poi") or [], d + 1)
    yield from giu(rami, 1)


def aperture_di(r):
    """A page's openers as the bench tried them (banco.py APERTURE: a row's pop-up, a panel)."""
    return (r or {}).get("aperture") or []


def rami_tutti(r):
    """A page's tried choices at the first level: its own, then those each opener showed."""
    return list((r or {}).get("rami", [])) + [n for a in aperture_di(r) for n in a.get("rami", [])]


def nodi_pagina(r):
    """Every tried choice of a page, its openers' included, each with its depth."""
    yield from nodi(rami_tutti(r))


def salve(key, r):
    """(where, Salva result) for a page and for each opener with its own Salva: `key`, `key @ opener`.
    SALVA is keyed the same way."""
    if (r or {}).get("salva"):
        yield key, r["salva"]
    for a in aperture_di(r):
        if a.get("salva"):
            yield f"{key} @ {a['nome']}", a["salva"]


def campo_nodo(n):
    """The catalogue field a tried choice belongs to: its name, or its label for a box with none."""
    return n.get("n") or n.get("id") or ("l:" + (n.get("l") or ""))


NON_PROVABILI = {}   # the school's: choices the bench never tries, and why


def non_provate(recs, rami=None):
    """The choices of the stored pages the bench never tried anywhere (the page, a choice's children,
    an opener), as (page, field, how many choices), those NON_PROVABILI gives a reason for left out;
    and NON_PROVABILI entries that match nothing."""
    rami = rami_carica() if rami is None else rami
    out, usate = [], set()
    for key, rec in recs.items():
        if "#" in key:
            continue
        campi = {}
        for c in scelte_pagina(key, rec):
            campo = c["campo"] or "l:" + c["l"]
            campi[campo] = campi.get(campo, 0) + c["n"]
        if not campi:
            continue
        motivi = NON_PROVABILI.get(key, {})
        provati = {campo_nodo(n) for n, _ in nodi_pagina(rami.get(key))}
        for campo, quante in campi.items():
            if campo in provati:
                continue
            m = next((m for m in motivi if m == campo or m == "*" or (m.startswith("*") and m[1:] in campo)), None)
            if m:
                usate.add((key, m))
                continue
            out.append((key, campo, quante))
    morte = [(k, m) for k, ms in NON_PROVABILI.items() for m in ms if (k, m) not in usate]
    return out, morte


def non_provate_errori(recs, rami=None):
    if not (rami_carica() if rami is None else rami):
        return []
    out, morte = non_provate(recs, rami)
    return ([f"{k}: {q} choice(s) of «{c}» never tried on the bench, at any level or under any opener: an opener "
             "in banco.py APERTURE, or a reason in NON_PROVABILI (dizionario.py)" for k, c, q in out]
            + [f"{k}: NON_PROVABILI «{m}» matches no untried choice (tried now, or gone): remove it" for k, m in morte])


def nome_box(b):
    nome = NOME_IN_VOCE.get(b.get("k"), b.get("k")) if b.get("voce") else (b.get("l") or b.get("n") or b.get("k") or "?")
    volte = b.get("x", 1)
    return nome[:50] + (f" ×{volte}" if volte > 1 else "")


def nome_nodo(n):
    nome = n.get("opt") if n.get("fa") == "opzione" else (n.get("l") or n.get("v") or n.get("n") or "?")
    riga = n.get("riga")
    return nome[:60] + (f" ({riga[:40]})" if riga else "")


def effetto(n):
    """What a tried choice did, in a line; '' if nothing visible."""
    parti = [f"{verbo} " + ", ".join(nome_box(b) for b in n[k][:4]) + (" …" if len(n[k]) > 4 else "")
             for k, verbo in CAMBI if n.get(k)]
    if n.get("chiedeAlSalva"):
        parti.append("Salva then asks: " + " / ".join(x[:90] for x in n["chiedeAlSalva"][:2]))
    if n.get("toglieAlSalva"):
        parti.append("Salva no longer asks: " + " / ".join(x[:90] for x in n["toglieAlSalva"][:2]))
    if "salverebbe" in n:
        parti.append("Salva would send" if n["salverebbe"] else "Salva would stop")
    if n.get("dialoghi"):
        parti.append("raises " + "; ".join(d[:80] for d in n["dialoghi"][:2]))
    if n.get("chiede") or [r for r in n.get("rete", []) if not FONT.search(r)]:
        parti.append("tries a request (stopped)")
    if n.get("errore"):
        parti.append("page script error: " + n["errore"][:80])
    return "; ".join(parti)


def trova_nodo(rami, campo, nome, riga):
    """The tried choice that is this catalogue choice: same field, same name (label, option or value)."""
    for n, d in nodi(rami):
        if d != 1 or (n.get("n") or n.get("id") or "") != campo:
            continue
        nomi = {fold(x) for x in (n.get("l"), n.get("opt"), n.get("v")) if x}
        if fold(nome) in nomi and (not riga or not n.get("riga") or fold(riga) == fold(n["riga"])):
            return n
    return None


def scelte_md(recs, oggi, rami=None):
    """portale/catalogo/scelte.md: every choice the crawl read, what the dictionary does with it, and
    what it did when tried on the offline bench (catalogo/rami.json)."""
    rami = rami_carica() if rami is None else rami
    per_pag = {k: scelte_pagina(k, r) for k, r in recs.items() if "#" not in k}
    tutte = [c for v in per_pag.values() for c in v]
    tot = sum(c["n"] for c in tutte)
    conta_st = {s: sum(c["n"] for c in tutte if c["stato"] == s) for s, _ in STATI}
    senza_nome = sum(c["n"] for c in tutte if not c["nome"] and not c["riga"])
    js = sum(c["n"] for c in tutte if c["js"])
    voci = sum(len(r.get("voci") or []) for k, r in recs.items() if "#" not in k)
    L = ["# Every choice on the SIDI PTOF portal", "",
         f"<!-- Generated by portale/dizionario.py scelte --write on {oggi}; do not edit by hand. -->", "",
         "Every choice the crawl read (a tick box, a radio, a dropdown option; a grid's radio once per row), "
         "what the dictionary does with it, and what it did when tried on a copy of the page: the PTOF's version of "
         "impresa-in-un-minuto's `docs/sue-branches.md`. A `nominata` choice is one a guide tells the head teacher to pick, "
         "and `catalogo.py check` holds every such pick to a choice on the page (`scelte` in "
         "[dizionario.py](../dizionario.py)). Checklist voci are counted apart "
         f"({voci} voci; the guides' numbered and named voci are held by `VOCI_GUIDA`).", "",
         f"**{tot} choices** on {sum(1 for v in per_pag.values() if v)} pages.", "",
         "| State | Choices | Meaning |", "|---|---:|---|"]
    L += [f"| {s} | {conta_st[s]} | {m} |" for s, m in STATI]
    pagine_rami = {k: r for k, r in rami.items() if k in per_pag}
    if pagine_rami:
        tutti_nodi = [(k, n, d) for k, r in pagine_rami.items() for n, d in nodi_pagina(r)]
        primo = sum(1 for _, _, d in tutti_nodi if d == 1)
        sotto = len(tutti_nodi) - primo
        fa = sum(1 for _, n, _ in tutti_nodi if effetto(n))
        salva_n = sum(1 for _, n, _ in tutti_nodi if n.get("chiedeAlSalva") or n.get("toglieAlSalva") or "salverebbe" in n)
        rete = sum(1 for _, n, _ in tutti_nodi if n.get("chiede") or [x for x in n.get("rete", []) if not FONT.search(x)])
        err = sum(1 for _, n, _ in tutti_nodi if n.get("errore"))
        fedeli = sum(1 for r in pagine_rami.values() if r.get("fedele"))
        con_salva = sum(1 for r in pagine_rami.values() if r.get("salva"))
        aperture = [(k, a) for k, r in pagine_rami.items() for a in aperture_di(r)]
        mai, _ = non_provate(recs, rami)
        date = sorted({r.get("provato", "") for r in pagine_rami.values()})
        tagli = [(k, n) for k, n, _ in tutti_nodi if n.get("poiTroncato")]
        non_provati = [(k, n) for k, n, _ in tutti_nodi if n.get("poiNonProvati")]
        L += ["", "Tried, as SUE tries its draft:", "",
              f"- **{primo} choices tried on {len(pagine_rami)} pages, plus {sotto} under the choices that open boxes** "
              "(three levels, at most 30 a level, as SUE's `then`), on copies of the pages in a local browser with every "
              f"request cut off ([banco.py](../banco.py), {', '.join(date)}). Nothing was ticked on the portal: the "
              "PTOF has one real copy per school, so the pane saved each page as it stands (`SIDI.istantanea`) and "
              "the bench reloads that copy before every choice.",
              f"- {fedeli} of {len(pagine_rami)} copies are faithful: crawled on the bench, each gives the same "
              "fingerprint as the catalogue's record of the live page."
              + ("" if fedeli == len(pagine_rami) else " The others are flagged in [rami.json](rami.json) (`diff`)."),
              f"- What the bench left, as SUE's branches page counts it: **{len(tagli)} choices with more under them than "
              f"were tried** (`poiTroncato`), **{len(non_provati)} choices at the last level that open boxes never tried "
              "themselves** (`poiNonProvati`)"
              + (": " + "; ".join(f"`{k}` {nome_nodo(n)} ({n.get('poiTroncato') or n.get('poiNonProvati')})"
                                 for k, n in (tagli + non_provati)[:12]) if tagli or non_provati else "")
              + ". `catalogo.py check` fails on a cut (raise FIGLI in banco.py).",
              f"- **{len(aperture)} pop-ups and panels opened** on {len({k for k, _ in aperture})} pages (`APERTURE` in "
              "banco.py: what no choice opens, opened with the run's own calls), "
              f"{sum(a.get('provate') or 0 for _, a in aperture)} choices tried in them, and each one's own Salva: "
              + "; ".join(f"`{k}` {a['nome']} ({a.get('provate') or 0})" for k, a in aperture) + ".",
              f"- **{len(mai)} choices never tried anywhere without a reason**; the others never tried are "
              "in `NON_PROVABILI` (dizionario.py), each with why (a locked box, a template row, a blank form the "
              "plan leaves). `catalogo.py check` fails on one with no reason.",
              f"- {fa} did something a person would see; {salva_n} change what Salva asks or whether it would send; "
              f"{rete} tried a request (stopped by the guard and the cut); {err} raised a page script error.",
              f"- Salva was pressed on {con_salva} pages as they stand and with every box emptied: the page's own "
              "rules, below. Rules the server keeps (text limits, Innovazione's Stato and Approfondimento for a "
              "ticked voce, which the page's code does not check) are not on the bench: the map has them from the "
              "Guida Operativa."]
    else:
        L += ["", "What the crawl did not see:", "",
              f"- **None of the {tot} was tried.** Run the offline bench ([banco.py](../banco.py)) to try them on "
              f"copies of the pages. {js} sit on fields the page's own scripts name."]
    L += [(f"- {senza_nome} choices have no name the crawl could read (no label and no table row)."
           if senza_nome else "- Every choice has a name: its label, its menu option, its table row (the crawl "
           "reads a grid's or a list's row since 5 December 2026), or «Altro» from the text box after it."), "",
          "## What the guides' picks do", "",
          "Every choice a guide names, and what it did on the bench. «nothing visible» means the choice opened, "
          "hid and required nothing on the page itself (the server may still read it).", "",
          "| Page | Field | Choice | Tried offline |", "|---|---|---|---|"]
    visti = set()
    for k, v in per_pag.items():
        for c in v:
            if c["stato"] != "nominata" or (k, c["campo"], c["nome"], c["riga"]) in visti:
                continue
            visti.add((k, c["campo"], c["nome"], c["riga"]))
            n = trova_nodo(rami_tutti(pagine_rami[k]), c["campo"], c["nome"], c["riga"]) if k in pagine_rami else None
            prova = ("not tried yet (no bench result for the page)" if k not in pagine_rami else
                     "already chosen on the copy" if n is None else (effetto(n) or "nothing visible"))
            nome = c["nome"][:60] + (f" ({c['riga'][:40]})" if c["riga"] else "")
            L.append(f"| `{k}` | `{c['campo'][:40]}` | {nome} | {prova.replace('|', '/')} |")
    if pagine_rami:
        L += ["", "## Salva, as each page checks it", "",
              "Salva pressed on the copy with every box emptied (`obbligatori`): the page's own list of what it "
              "requires. «Today» is Salva on the copy as it stands, before the head teacher fills it.", ""]
        for pk, r in pagine_rami.items():
            for k, sv in salve(pk, r):
                regole = [x for x in sv.get("obbligatori", []) if not x.startswith("Attenzione")]
                oggi_e = [x for x in sv.get("oggi", []) if not x.startswith("Attenzione")]
                if sv.get("disabilitato"):
                    L.append(f"- `{k}` (`{sv['bottone']}`): disabled on the page, nothing to save here")
                    continue
                if sv.get("erroreJs") and not regole:
                    L.append(f"- `{k}` (`{sv['bottone']}`): its handler throws ({'; '.join(sv['erroreJs'])}), "
                             "so nothing is sent; the page's own code, not the copy (see mappa-sidi.md)")
                    continue
                L.append(f"- `{k}` (`{sv['bottone']}`): " + ("; ".join(regole) if regole else
                         ("nothing required, it would send" if sv.get("salverebbeVuota") else "no rule shown")))
                if oggi_e:
                    L.append(f"  - Today: " + "; ".join(oggi_e))
        L += ["", "## Choices that change something", "",
              "Grouped by what they did; the full list, with every choice that did nothing, is "
              "[rami.json](rami.json).", ""]
        for k, r in pagine_rami.items():
            gruppi = {}
            for n, d in nodi_pagina(r):
                e = effetto(n)
                if e:
                    gruppi.setdefault((d, n.get("fa"), e), []).append(nome_nodo(n))
            if not gruppi:
                continue
            L.append(f"- `{k}`")
            for (d, fa_, e), nomi in sorted(gruppi.items(), key=lambda x: (x[0][0], -len(x[1]))):
                chi = ", ".join(nomi[:3]) + (f" and {len(nomi) - 3} more" if len(nomi) > 3 else "")
                L.append(f"  - {('', 'under it, ', 'two levels under, ')[min(d, 3) - 1]}{fa_} {chi}: {e}")
    L += ["", "## By page", "", "| Page | Choices | " + " | ".join(s for s, _ in STATI) + " | no name | script | tried | did something |",
          "|---|---:|" + "---:|" * (len(STATI) + 4)]
    for k, v in per_pag.items():
        if not v:
            continue
        n = lambda pred: sum(c["n"] for c in v if pred(c))  # noqa: E731
        nn = list(nodi_pagina(pagine_rami[k])) if k in pagine_rami else []
        L.append(f"| `{k}` | {n(lambda c: True)} | " + " | ".join(str(n(lambda c, s=s: c['stato'] == s) or "") for s, _ in STATI)
                 + f" | {n(lambda c: not c['nome'] and not c['riga']) or ''} | {n(lambda c: c['js']) or ''}"
                 + f" | {len(nn) if k in pagine_rami else '-'} | {sum(1 for x, _ in nn if effetto(x)) or ''} |")
    return "\n".join(L) + "\n"



# ---------------------------------------------------------------- the school's tables
# A school's portale/ holds its DIZIONARIO, VOCI_GUIDA, ALLEGATI, SALVA and NON_PROVABILI as data,
# dizionario_scuola.json (dizionario_formato.py: no Python per school), or, written before that format,
# as dizionario_scuola.py with the helpers above; both at once is an error. Read from the school found
# (scuola.py) by its path, never by the import path, where another school's file could come first. A
# school just discovered has empty tables. (Run as a script, main() below reads them through the module
# `dizionario`.)
_DATI = scuola.PORTALE / "dizionario_scuola.json"
_TABELLE = scuola.PORTALE / "dizionario_scuola.py"
if __name__ != "__main__":
    if _DATI.is_file() and _TABELLE.is_file():
        sys.exit(f"{scuola.PORTALE}: dizionario_scuola.json and dizionario_scuola.py, one school's tables twice: "
                 "keep the .json (dizionario_formato.py esporta writes it from the .py)")
    if _DATI.is_file():
        import dizionario_formato as _df
        try:
            _t = _df.carica(_DATI)
        except _df.Errore as _e:
            sys.exit(str(_e))
        ALLEGATI, DIZIONARIO, NON_PROVABILI, SALVA, VOCI_GUIDA = (_t["ALLEGATI"], _t["DIZIONARIO"], _t["NON_PROVABILI"],
                                                                  _t["SALVA"], _t["VOCI_GUIDA"])
    elif _TABELLE.is_file():
        import importlib.util as _iu
        _spec = _iu.spec_from_file_location("dizionario_scuola", _TABELLE)
        _ds = _iu.module_from_spec(_spec)
        sys.modules["dizionario_scuola"] = _ds
        _spec.loader.exec_module(_ds)
        ALLEGATI, DIZIONARIO, NON_PROVABILI, SALVA, VOCI_GUIDA = (_ds.ALLEGATI, _ds.DIZIONARIO, _ds.NON_PROVABILI,
                                                                  _ds.SALVA, _ds.VOCI_GUIDA)

def main(argv):
    sys.path.insert(0, str(HERE))
    import catalogo
    recs = catalogo.stored()
    if len(argv) > 1 and argv[1] == "scelte":
        import datetime
        md = scelte_md(recs, datetime.date.today().isoformat())
        if "--write" in argv:
            (catalogo.CAT / "scelte.md").write_text(md)
            print("wrote portale/catalogo/scelte.md")
        else:
            print(md)
        return
    only = argv[1] if len(argv) > 1 else None
    for key, rec in recs.items():
        if "#" in key or (only and key != only):
            continue
        print(f"\n== {key}")
        for it in items(rec):
            e = entry_for(key, it)
            name = it.get("voce") or it.get("n") or it.get("id") or ""
            print(f"  {(e or {}).get('fa', '??'):8} {name[:45]:45} {it.get('l', '')[:35]:35} {(e or {}).get('fonte', '')}")


if __name__ == "__main__":   # as the module `dizionario`, so the school's tables are read
    import dizionario
    dizionario.main(sys.argv)
