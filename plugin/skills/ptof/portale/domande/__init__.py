#!/usr/bin/env python3
"""The pre-flight questions: every fact only the head teacher knows, asked once, before anything opens.

impresa-in-un-minuto asks a pratica's open questions in one message (the recipe's `asks`, gated
with `if:`), and its runner refuses to start until every one is answered. Here the questions are
the guides' inline facts: every gap a guide leaves to them ([…], A / B, "spunta solo se vero",
"Presente a regime solo se …") is linked to one question by a marker written right after it:

    … [raccoglie le segnalazioni,]<!--q:ben-referente-segnalazioni--> predispone …
    **1.3 e-Policy** · spunta solo se vero<!--q:ben-epolicy-->
    **2.2-2.3**: spunta solo se la scuola fa davvero quel percorso<!--q:ben-2-2,ben-2-3-->

The marker is an HTML comment, so the guide reads as before. `<!--q:-->` says "not a fact": a
bracket that is a rule of the portal, the legend, an example. One question can feed several gaps
on several pages (the tutor and the orientatore, a funzione strumentale's name): that is the dedupe.

A question (`Q`) has:
    id       short, lower-case, hyphens; the guide's prefix when it is one page's (ben-, con-, pdm-)
    domanda  Italian, as tu, one idea a sentence, no software words (`voce` below): the user reads it
    tipo     SI_NO (Sì / No), SCELTA (one of `opzioni`) or TESTO (their words)
    opzioni  SCELTA only: the choices, as the user reads them; for a gap that offers alternatives
             (`[incontri / un percorso]`) they are the gap's own alternatives
    non_so   what "Non so" (always offered) does: SI_NO "No" (untick, drop the phrase, the
             cautious Stato) unless it says otherwise; SCELTA one of opzioni, or "" (leave the
             box as it is on the portal, drop the phrase); TESTO the text written instead ("" =
             drop the phrase)
    quando   asked only once an earlier answer holds, like SUE's `if:`: ("id", "Sì") or
             ("id", ("a", "b")), or a list of them (all must hold). Not asked = answered "Non so"
    esempio  TESTO: what an answer looks like
    forma    TESTO going into a box of a fixed shape: DATA (a datepicker: kept as gg/mm/aaaa, a
             day after today refused) or NUMERO (digits; «tre» is kept as 3). Checked when the user
             answers (`rispondi`), so a «una ventina» is asked again then, not found by the plan
    massimo  TESTO: the most characters the box takes (the page's maxlength), checked then too
    nota     for Claude: what the answer decides on the portal (never read to them)

What an answer does to the gap its marker follows (the fill plan applies it):
    SI_NO    Sì keeps the bracket's text (brackets dropped), No drops it; after a "solo se" it
             decides the tick or the Stato the sentence names
    SCELTA   the option's text replaces the whole bracket
    TESTO    the answer replaces the "…" inside the bracket (`[Attività: …]` -> "Attività: laboratori"),
             or the whole bracket when it has no "…"
    ""       (non_so "") the bracket is dropped; a tick or a box is left as it is on the portal

The answers: a JSON file `{"risposte": {"<id>": "Sì" | "No" | "Non so" | "<option>" | "<text>"}}`,
kept outside the repo or checked with the private-terms check first (they are school facts).

    python3 portale/domande                    how many questions, by guide, how many gated
    python3 portale/domande elenco [GUIDE]     every question in order, as the user reads it, with
                                               where it is used (guide lines, dictionary entries)
    python3 portale/domande restano FILE       the questions FILE does not answer yet (gates applied)
    python3 portale/domande inventate [--out FILE]   made-up answers to every question (a drafting
                                               gate's test plan: never the school's answers)
    python3 portale/domande prossime FILE [N]  the next N to ask in the chat, numbered, with choices
    python3 portale/domande rispondi FILE id=valore ...
                                               record answers, each checked first (an option by
                                               its words or number, «non so»); a changed gate drops
                                               the answers it no longer opens
    python3 portale/domande check [GUIDE...]   every gap has a question, every question a gap,
                                               the voice holds, every `sua` entry is asked.
                                               Exit 1 on a problem. catalogo.py check runs it too
"""
import importlib
import json
import pkgutil
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PORTALE = HERE.parent
sys.path.insert(0, str(PORTALE))
import scuola  # noqa: E402  (before dizionario: the school's)
scuola.richiedi()
SCUOLA = scuola.monta(sys.modules[__name__], "domande")   # the school's question modules join this package
import dizionario  # noqa: E402
from dizionario import GUIDE, fold  # noqa: E402

SI_NO, SCELTA, TESTO = "si_no", "scelta", "testo"
TIPI = (SI_NO, SCELTA, TESTO)
SI, NO, NON_SO = "Sì", "No", "Non so"
DATA, NUMERO = "data", "numero"
FORME = (DATA, NUMERO)


def Q(id, domanda, tipo=SI_NO, opzioni=None, non_so=None, quando=None, esempio=None, nota="", forma=None,
      massimo=None):
    if non_so is None:
        non_so = NO if tipo == SI_NO else ""
    if quando and isinstance(quando, tuple):
        quando = [quando]
    return {"id": id, "domanda": domanda, "tipo": tipo, "opzioni": list(opzioni or []), "non_so": non_so,
            "quando": quando or [], "esempio": esempio, "nota": nota, "forma": forma, "massimo": massimo}


MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre",
        "novembre", "dicembre"]
NUMERI = ["zero", "uno", "due", "tre", "quattro", "cinque", "sei", "sette", "otto", "nove", "dieci", "undici",
          "dodici", "tredici", "quattordici", "quindici", "sedici", "diciassette", "diciotto", "diciannove", "venti"]


def data_di(a, oggi=None):
    """A date as the portal's datepickers want it (gg/mm/aaaa), from 12/12/2026, 12-12-26, 12.12.2026
    or «12 dicembre 2026»; ValueError for anything else or a day after today (the pickers stop at
    today). The plan's `Data` uses it too."""
    from datetime import date
    a = (a or "").strip()
    m = re.fullmatch(r"(\d{1,2})\s*[/.\-]\s*(\d{1,2})\s*[/.\-]\s*(\d{2}|\d{4})", a)
    if m:
        g, me, an = (int(x) for x in m.groups())
    else:
        m = re.fullmatch(r"(\d{1,2})\s+([a-zà]+)\s+(\d{4})", a.lower())
        if not m or m.group(2) not in MESI:
            raise ValueError(f"«{a}» is not a date (gg/mm/aaaa)")
        g, me, an = int(m.group(1)), MESI.index(m.group(2)) + 1, int(m.group(3))
    an += 2000 if an < 100 else 0
    try:
        d = date(an, me, g)
    except ValueError:
        raise ValueError(f"«{a}» is not a date") from None
    if d > (oggi or date.today()):
        raise ValueError(f"«{a}» is after today: the portal takes only past dates")
    return d.strftime("%d/%m/%Y")


_FINE = __import__("datetime").date(2100, 1, 1)   # an esempio shows the shape: any day will do


def numero_di(a):
    """A whole number as digits: «12», «tre» (up to venti); ValueError for anything else."""
    a = (a or "").strip()
    if re.fullmatch(r"\d+", a):
        return str(int(a))
    if fold(a) in NUMERI:
        return str(NUMERI.index(fold(a)))
    raise ValueError(f"«{a}» is not a number")


def opzioni_di(q):
    """What the user can answer, "Non so" last."""
    base = [SI, NO] if q["tipo"] == SI_NO else list(q["opzioni"])
    return base + [NON_SO]


# ---------------------------------------------------------------- loading

MOTORE = ("__main__", "formato")   # the engine's own modules in this package: no questions


def moduli():
    """Every question module of the school, in name order (one per guide, plus comuni): its Python
    modules and its data files (`<name>.json`, domande/formato.py); one name, one of the two."""
    out = {}
    for m in pkgutil.iter_modules([SCUOLA]):
        if m.name.startswith("test") or m.name in MOTORE:
            continue
        out[m.name] = importlib.import_module(f"domande.{m.name}")
    from domande import formato
    for f in sorted(Path(SCUOLA).glob("*.json")):
        if f.stem in out:
            raise SystemExit(f"domande: {f.stem}.py and {f.name} are both questions for one name: keep one")
        out[f.stem] = formato.Modulo(f)
    return [out[k] for k in sorted(out)]


def tutte():
    """All questions in asking order: comuni first, then each module's in its own order."""
    mods = moduli()
    mods.sort(key=lambda m: (getattr(m, "ORDINE", 50), m.__name__))
    out = []
    for m in mods:
        for q in getattr(m, "DOMANDE", []):
            q = dict(q)
            q["modulo"] = m.__name__.split(".")[-1]
            out.append(q)
    return out


# ---------------------------------------------------------------- the guides' gaps

MARCA = re.compile(r"<!--q:([^>]*?)-->")
# A bracket that is not a link's text ([x](url)) nor a task box ([ ], [x]): a gap.
PARENTESI = re.compile(r"\[(?!\s?\]|x\])([^\[\]]+)\](?!\()")
CHIUSE = "*_`"   # emphasis or code closing right after a bracket: the marker may follow it
SOLO_SE = re.compile(r"solo\s+se\b", re.I)
VICINO = 300   # how far after a "solo se" its marker may be (the condition can wrap to the next line)


def guide(solo=None):
    out = sorted(GUIDE.glob("*.md"))
    if solo:
        out = [p for p in out if p.name in solo]
    return out


def riga(text, pos):
    return text.count("\n", 0, pos) + 1


def lacune_guida(p):
    """The gaps of one guide: dicts with file, line, kind ("parentesi" / "solo se"), text, ids (None =
    no marker; [] = marked as not a fact)."""
    text = p.read_text()
    out = []
    for m in PARENTESI.finditer(text):
        dopo = m.end()
        while dopo < len(text) and text[dopo] in CHIUSE:   # `**[x]**<!--q:…-->`: past the emphasis
            dopo += 1
        mk = MARCA.match(text, dopo)
        out.append({"file": p.name, "riga": riga(text, m.start()), "tipo": "parentesi", "testo": m.group(1),
                    "ids": ids_di(mk) if mk else None, "fine": mk.end() if mk else m.end()})
    sose = list(SOLO_SE.finditer(text))
    for i, m in enumerate(sose):
        stop = min(m.end() + VICINO, sose[i + 1].start() if i + 1 < len(sose) else len(text))
        para = text.find("\n\n", m.end())
        if para != -1:
            stop = min(stop, para)
        mk = MARCA.search(text, m.end(), stop)
        out.append({"file": p.name, "riga": riga(text, m.start()), "tipo": "solo se",
                    "testo": " ".join(text[max(0, m.start() - 50):m.end() + 60].split()),
                    "ids": ids_di(mk) if mk else None, "fine": mk.end() if mk else m.end()})
    return out


def ids_di(mk):
    return [x.strip() for x in mk.group(1).split(",") if x.strip()]


def marcatori(p):
    """Every marker of a guide: (line, [ids], heading path) — a marker may also stand alone, after a
    gap the two patterns don't catch (an A / B choice in prose)."""
    text = p.read_text()
    out = []
    for m in MARCA.finditer(text):
        out.append((riga(text, m.start()), ids_di(m)))
    return out


def dove_usate(solo=None):
    """id -> [(file, line)] for every marker."""
    out = {}
    for p in guide(solo):
        for r, ids in marcatori(p):
            for i in ids:
                out.setdefault(i, []).append((p.name, r))
    return out


def voci_dizionario(dove):
    """For each question id, the dictionary entries (page, campo) whose fonte section holds its marker."""
    out = {}
    for key, entries in dizionario.DIZIONARIO.items():
        for e in entries:
            name = e["fonte"].split("#")[0]
            righe = sezione_righe(e["fonte"])
            if righe is None:
                continue
            for qid, posti in dove.items():
                if any(f == name and righe[0] <= r <= righe[1] for f, r in posti):
                    out.setdefault(qid, []).append((key, e["campo"], e["fa"]))
    return out


def sezione_righe(fonte):
    """The first and last line of a fonte's section in its file (1-based), or None."""
    p = dizionario.resolve(fonte)
    if not p or p.parent != GUIDE:
        return None
    lines = p.read_text().splitlines()
    if "#" not in fonte:
        return (1, len(lines))
    want = fold(fonte.split("#", 1)[1])
    for i, line in enumerate(lines):
        m = re.match(r"(#+)\s", line)
        if m and want in fold(line):
            level = len(m.group(1))
            for j in range(i + 1, len(lines)):
                n = re.match(r"(#+)\s", lines[j])
                if n and len(n.group(1)) <= level:
                    return (i + 1, j)
            return (i + 1, len(lines))
    return None


# ---------------------------------------------------------------- their voice

# Formal address (Lei), as impresa-in-un-minuto's bench/test_voice.py looks for it.
LEI = re.compile(
    r"\b(Lei|Suo|Suoi|Sua|Sue)\b"
    r"|\b(Spunti|Indichi|Scelga|Scriva|Inserisca|Selezioni|Clicchi|Verifichi|Confermi|Dica|Vuole|Può|Ha)\b"
    r"|\bLe (chiedo|dico|serve)\b")
# Software and portal-mechanics words: a question is about the school, never about the portal.
SOFTWARE = re.compile(
    r"\b(portale|SIDI|campo(?! estivo)|campi(?! estivi)|casella|caselle|spunt\w*|checkbox|menu|tendina|pulsante|clic\w*|salva\w*|"
    r"file|link|browser|pagina|form|guida|guide|marcatore|dizionario|script|sistema|online|scheda|record|"
    r"inserisci|incolla|copia|testo da incollare|voce|voci|template|ok|database|upload|download)\b", re.I)
PAROLE_FRASE = 28   # one idea a sentence


def voce_errori(q):
    out = []
    t = q["domanda"]
    for m in LEI.finditer(t):
        out.append(f"formal address «{m.group(0)}» (the user is tu)")
    for m in SOFTWARE.finditer(t):
        out.append(f"a software or portal word «{m.group(0)}» (ask about the school, not the portal)")
    if "?" not in t:
        out.append("no question mark")
    for frase in re.split(r"(?<=[.?!])\s+", t):
        n = len(frase.split())
        if n > PAROLE_FRASE:
            out.append(f"a sentence of {n} words (at most {PAROLE_FRASE}: one idea a sentence)")
    for o in q["opzioni"]:
        for m in SOFTWARE.finditer(o):
            out.append(f"option «{o}»: software or portal word «{m.group(0)}»")
    return out


# ---------------------------------------------------------------- the check

def errori(solo=None):
    """Every problem, as lines (empty = clean). `solo`: only these guide files (and their questions)."""
    out = []
    qs = tutte()
    per_id = {}
    for q in qs:
        where = f"domande/{q['modulo']}.py «{q['id']}»"
        if q["id"] in per_id:
            out.append(f"{where}: id also in domande/{per_id[q['id']]['modulo']}.py")
        per_id[q["id"]] = q
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", q["id"]):
            out.append(f"{where}: id must be lower-case words joined by hyphens")
        if q["tipo"] not in TIPI:
            out.append(f"{where}: tipo {q['tipo']!r} is not one of {', '.join(TIPI)}")
        if q["tipo"] == SCELTA:
            if len(q["opzioni"]) < 2:
                out.append(f"{where}: a SCELTA needs at least two opzioni")
            if q["non_so"] and q["non_so"] not in q["opzioni"]:
                out.append(f"{where}: non_so «{q['non_so']}» is not one of the opzioni (or \"\")")
        elif q["opzioni"]:
            out.append(f"{where}: opzioni only on a SCELTA")
        if q["tipo"] == SI_NO and q["non_so"] not in (SI, NO, ""):
            out.append(f"{where}: a SI_NO's non_so is \"Sì\", \"No\" or \"\" (leave it as it is)")
        if NON_SO in q["opzioni"]:
            out.append(f"{where}: \"Non so\" is always offered, don't list it")
        if (q.get("forma") or q.get("massimo")) and q["tipo"] != TESTO:
            out.append(f"{where}: forma and massimo only on a TESTO")
        if q.get("forma") not in (None,) + FORME:
            out.append(f"{where}: forma {q['forma']!r} is not one of {', '.join(FORME)}")
        if q.get("massimo") is not None and not (isinstance(q["massimo"], int) and q["massimo"] > 0):
            out.append(f"{where}: massimo is a number of characters")
        if q.get("forma") and q.get("esempio"):
            try:
                normalizza(q, q["esempio"]) if q["forma"] != DATA else data_di(q["esempio"], oggi=_FINE)
            except ValueError as e:
                out.append(f"{where}: its esempio doesn't fit its forma ({e})")
        out += [f"{where}: {e}" for e in voce_errori(q)]
    seen = {}
    for q in qs:
        k = fold(q["domanda"])
        if k in seen:
            out.append(f"«{q['id']}» asks the same as «{seen[k]}»: one question, several markers")
        seen[k] = q["id"]
    prima = set()
    for q in qs:
        for dep, val in q["quando"]:
            d = per_id.get(dep)
            if d is None:
                out.append(f"«{q['id']}»: quando names «{dep}», no such question")
            elif dep not in prima:
                out.append(f"«{q['id']}»: quando names «{dep}», asked after it (gates go to earlier questions)")
            else:
                for v in (val if isinstance(val, tuple) else (val,)):
                    if v not in opzioni_di(d):
                        out.append(f"«{q['id']}»: quando wants «{v}» from «{dep}», not one of its answers")
        prima.add(q["id"])

    # gaps <-> questions
    usate = set()
    for p in guide():
        for g in lacune_guida(p):
            if g["ids"] is None:
                if not solo or p.name in solo:
                    out.append(f"{g['file']}:{g['riga']}: {g['tipo']} with no <!--q:id--> marker: «{g['testo'][:90]}»")
        for r, ids in marcatori(p):
            for i in ids:
                usate.add(i)
                if i not in per_id and (not solo or p.name in solo):
                    out.append(f"{p.name}:{r}: marker names «{i}», no such question")
    for q in qs:
        if q["id"] not in usate and (not solo or any(q["modulo"] == modulo_di(s) for s in solo)):
            out.append(f"domande/{q['modulo']}.py «{q['id']}»: no guide gap uses it")

    # every `sua` entry of the dictionary is asked: its source section holds a question's marker
    dove = dove_usate()
    voci = voci_dizionario({k: v for k, v in dove.items() if k in per_id})
    coperte = {(key, campo) for lst in voci.values() for key, campo, _ in lst}
    for key, entries in dizionario.DIZIONARIO.items():
        for e in entries:
            if e["fa"] != dizionario.SUA:
                continue
            if solo and e["fonte"].split("#")[0] not in solo:
                continue
            if (key, e["campo"]) not in coperte:
                out.append(f"dizionario {key} «{e['campo']}» is `sua`, and {e['fonte']} has no question's marker")
    return out


def modulo_di(guida):
    return re.sub(r"[^a-z0-9]+", "_", guida.removesuffix(".md"))


# ---------------------------------------------------------------- answers

def carica_risposte(path):
    data = json.loads(Path(path).read_text())
    return data.get("risposte", data)


def vale(q, risposte):
    """Their answer to q as the plan reads it: the answer, or non_so's effect when the user said "Non so"
    or the question was not asked. Returns (answer, asked)."""
    a = risposte.get(q["id"])
    if a is None or a == NON_SO:
        return (q["non_so"], a is not None)
    return (a, True)


def da_chiedere(q, risposte, per_id):
    """Is q asked, given the answers so far (its gates)?"""
    for dep, val in q["quando"]:
        want = val if isinstance(val, tuple) else (val,)
        a = risposte.get(dep)
        if a is None or a not in want:
            return False
        if not da_chiedere(per_id[dep], risposte, per_id):
            return False
    return True


def risposte_errori(risposte):
    """Answers that name no question or aren't one of its answers. A text must be as `rispondi`
    records it (normalizza): a string, not empty, no spaces or line breaks at its ends; a file
    written by hand may not be, and the plan would then turn on them (a blank text is not «non so»)."""
    per_id = {q["id"]: q for q in tutte()}
    out = []
    for k, v in risposte.items():
        q = per_id.get(k)
        if q is None:
            out.append(f"«{k}»: no such question")
        elif q["tipo"] != TESTO and v not in opzioni_di(q):
            out.append(f"«{k}»: «{v}» is not one of {opzioni_di(q)}")
        elif q["tipo"] == TESTO and v != NON_SO and (not isinstance(v, str) or not v.strip() or v != v.strip()):
            out.append(f"«{k}»: «{v}» is not a text as `domande rispondi` records it (not empty, no spaces or "
                       "line breaks at its ends; «Non so» for none)")
    return out


# ---------------------------------------------------------------- CLI

def cmd_conta(_):
    qs = tutte()
    per = {}
    for q in qs:
        per.setdefault(q["modulo"], []).append(q)
    dove = dove_usate()
    cond = sum(1 for q in qs if q["quando"])
    multi = sum(1 for q in qs if len({f for f, _ in dove.get(q["id"], [])}) > 1)
    print(f"{len(qs)} questions ({cond} asked only after an earlier answer; {len(qs) - cond} at most to ask at once),"
          f" {multi} used on more than one guide")
    for m, lst in per.items():
        print(f"  {m:28} {len(lst):4}")
    gaps = sum(1 for p in guide() for g in lacune_guida(p) if g["ids"])
    nonfatti = sum(1 for p in guide() for g in lacune_guida(p) if g["ids"] == [])
    print(f"{gaps} gaps in the guides answered by a question, {nonfatti} marked as not a fact")


def cmd_elenco(argv):
    solo = set(argv) or None
    dove = dove_usate()
    voci = voci_dizionario(dove)
    for q in tutte():
        posti = dove.get(q["id"], [])
        if solo and not any(f in solo for f, _ in posti):
            continue
        gate = " · solo se " + ", ".join(f"{d} = {v}" for d, v in q["quando"]) if q["quando"] else ""
        print(f"\n[{q['id']}]{gate}\n  {q['domanda']}\n  → {' / '.join(opzioni_di(q))}"
              + (f"  (es. {q['esempio']})" if q["esempio"] else ""))
        print("  guide: " + ", ".join(f"{f}:{r}" for f, r in posti))
        if voci.get(q["id"]):
            print("  dizionario: " + ", ".join(sorted({f"{k} «{c}»" for k, c, _ in voci[q['id']]})))


def cmd_restano(argv):
    if not argv:
        sys.exit("usage: domande restano FILE")
    risposte = carica_risposte(argv[0])
    bad = risposte_errori(risposte)
    for b in bad:
        print("!", b)
    qs = tutte()
    per_id = {q["id"]: q for q in qs}
    left = [q for q in qs if q["id"] not in risposte and da_chiedere(q, risposte, per_id)]
    for q in left:
        print(f"[{q['id']}] {q['domanda']}  → {' / '.join(opzioni_di(q))}")
    print(f"\n{len(left)} still to ask ({len(risposte)} answered)")
    sys.exit(1 if bad else 0)


def restano(risposte):
    """The questions still to ask, in order: not answered, and their gates hold."""
    qs = tutte()
    per_id = {q["id"]: q for q in qs}
    return [q for q in qs if q["id"] not in risposte and da_chiedere(q, risposte, per_id)]


def cmd_prossime(argv):
    """The next N questions (default 8), numbered, as Claude asks them in the chat: the gates
    of later questions depend on these answers, so ask in this order and record before the next."""
    if not argv:
        sys.exit("usage: domande prossime FILE [N]")
    p = Path(argv[0])
    risposte = carica_risposte(p) if p.exists() else {}
    n = int(argv[1]) if len(argv) > 1 else 8
    left = restano(risposte)
    for i, q in enumerate(left[:n], 1):
        print(f"{i}. [{q['id']}] {q['domanda']}")
        if q["tipo"] != TESTO:
            print("   " + " / ".join(opzioni_di(q)))
        elif q.get("esempio"):
            print(f"   (per esempio: {q['esempio']})")
    print(f"\n{len(left)} still to ask, {len(risposte)} answered")


def inventate():
    """A made-up answer for every question (the rehearsal's `--inventate`): Sì, the first option, or
    for a TESTO the shape its `forma` asks (a past date, 3) and otherwise words, «testo di prova»,
    cut to its `massimo`. A TESTO with no forma must take any words: test_piano holds the plan to
    that, so a box of fixed shape can't go unmarked."""
    out = {}
    for q in tutte():
        if q["tipo"] == SI_NO:
            a = SI
        elif q["tipo"] == SCELTA:
            a = q["opzioni"][0]
        else:
            a = {DATA: "12/11/2026", NUMERO: "3"}.get(q.get("forma"), "testo di prova")
        out[q["id"]] = a[:q["massimo"]] if q.get("massimo") else a
    return out


def normalizza(q, a):
    """Their answer as the file holds it, or raise ValueError. «non so» in any case is NON_SO; an
    option may be given by its number (1-based) or its words, folded."""
    a = (a or "").strip()
    if fold(a) in ("non so", "nonso"):
        return NON_SO
    if q["tipo"] in (SI_NO, SCELTA) and a.isdigit():   # by its number as listed, «Non so» last
        opzioni = opzioni_di(q)
        if 1 <= int(a) <= len(opzioni):
            return opzioni[int(a) - 1]
        raise ValueError(f"{q['id']}: «{a}» is not a number from 1 to {len(opzioni)}")
    if q["tipo"] == SI_NO:
        if fold(a) in ("si", "s", "yes"):
            return SI
        if fold(a) in ("no", "n"):
            return NO
        raise ValueError(f"{q['id']}: «{a}» is not Sì / No / Non so")
    if q["tipo"] == SCELTA:
        hit = [o for o in q["opzioni"] if fold(o) == fold(a)]
        if len(hit) == 1:
            return hit[0]
        raise ValueError(f"{q['id']}: «{a}» is none of: {' | '.join(q['opzioni'])}")
    if not a:
        raise ValueError(f"{q['id']}: an empty text (say «Non so» instead)")
    try:
        if q.get("forma") == DATA:
            a = data_di(a)
        elif q.get("forma") == NUMERO:
            a = numero_di(a)
    except ValueError as e:
        raise ValueError(f"{q['id']}: {e}" + (" (not held yet? answer «Non so»)" if "after today" in str(e)
                                               else "")) from None
    if q.get("massimo") and len(a) > q["massimo"]:
        raise ValueError(f"{q['id']}: «{a}» is {len(a)} characters, the box holds {q['massimo']}")
    return a


def cmd_rispondi(argv):
    """Record answers: domande rispondi FILE id=valore [id=valore ...]. Each is checked against its
    question first; nothing is written if one is wrong. Answering a gate again drops the answers
    its old value opened that no longer apply."""
    if len(argv) < 2:
        sys.exit("usage: domande rispondi FILE id=valore [id=valore ...]")
    p = Path(argv[0])
    data = json.loads(p.read_text()) if p.exists() else {"risposte": {}}
    risposte = data.setdefault("risposte", {})
    per_id = {q["id"]: q for q in tutte()}
    nuove, bad = {}, []
    for arg in argv[1:]:
        if "=" not in arg:
            bad.append(f"«{arg}»: not id=valore")
            continue
        qid, a = arg.split("=", 1)
        q = per_id.get(qid.strip())
        if q is None:
            bad.append(f"no question «{qid}»")
            continue
        try:
            nuove[q["id"]] = normalizza(q, a)
        except ValueError as e:
            bad.append(str(e))
    if bad:
        for b in bad:
            print("!", b)
        sys.exit(f"{len(bad)} answer(s) refused: nothing written")
    risposte.update(nuove)
    # answers whose gates no longer hold are dropped (asked again if a gate opens later)
    while True:
        tolte = [k for k in risposte if k in per_id and per_id[k]["quando"] and not da_chiedere(per_id[k], risposte, per_id)]
        if not tolte:
            break
        for k in tolte:
            del risposte[k]
    p.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    print(f"{len(nuove)} recorded; {len(restano(risposte))} still to ask")


def cmd_check(argv):
    solo = set(argv) or None
    bad = errori(solo)
    for b in bad:
        print(b)
    print(f"\n{len(tutte())} questions, {len(bad)} problem(s)")
    sys.exit(1 if bad else 0)


def cmd_inventate(args):
    """Made-up answers to every question, as a risposte file: the drafting gate's plan (never theirs)."""
    testo = json.dumps(inventate(), ensure_ascii=False, indent=1) + "\n"
    if "--out" in args:
        if args.index("--out") + 1 >= len(args):
            sys.exit("--out wants a file")
        out = Path(args[args.index("--out") + 1])
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(testo)
    else:
        sys.stdout.write(testo)


def main(argv):
    cmds = {"elenco": cmd_elenco, "restano": cmd_restano, "check": cmd_check, "conta": cmd_conta,
            "prossime": cmd_prossime, "rispondi": cmd_rispondi, "inventate": cmd_inventate}
    if argv and argv[0] not in cmds:
        sys.exit(__doc__)
    cmds[argv[0] if argv else "conta"](argv[1:])
