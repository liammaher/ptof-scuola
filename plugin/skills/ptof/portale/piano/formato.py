"""The recipes as data: a school's pages to fill written as JSON, no Python per school.

A school's piano/ folder may hold `<nome>.json` beside (or instead of) `<nome>.py`: the same
recipe, read by `piano.moduli()` in the same name order. This is what discovery writes for a new
school (Claude drafts it page by page; the engine checks it as it checks a module: every box against
the catalogue, every text against its limit, every question against domande/).

    {"formato": 1,
     "pagine": [ a page, or a scheda ],
     "niente": {"page key": "why nothing is filled there"},
     "trattenuti": [ {"chiave", "cosa", "perche", "tipo", "quanti"} ]}

A page is Pagina()'s arguments: {"chiave", "passi", "apri", "quando", "nota", "record", "nuovo",
"modale", "chiusura", "dopo"} (only "chiave" and "passi" are required). A scheda attività is Scheda()'s
arguments with "tipo": "scheda": {"tipo": "scheda", "pagina", "voce", "titolo", "classe",
"destinatari", "descrizione", "risultati", "obiettivi", "coppie", "pdm", "fondi", "fondo_altro", "rete",
"materiali", "professionali", "quando", "nota"}; a scheda already expanded (its "scheda" and "passi"
keys, as `esporta` writes it) is read as it is.

A step (passo) is what the helpers of piano/__init__ return: {"campo": {...}, "fa": "spunta" |
"scegli" | "testo" | "html" | "aggiungi" | "sostituisci", "valore", "quando"} or {"voce": "BEN|001|1|4",
"fa": "voce", "spunta", "stato", "approfondimento", "quando"}, and the rest those helpers write.

A value is a string, a number, true / false / null, or one of:
    {"frase": "text"}                 a text, its [brackets]<!--q:id--> answered (as a guide's text)
    {"citazione": ["para", …], "html": true}   paragraphs, each answered; as <p>…</p> when html
    {"risposta": "question-id", "mappa": {"answer": value, …}}   an answer (through mappa)
    {"testo": [value, …]}             parts joined into one text
    {"paragrafi": [value, …]}         one <p> per part, empty parts dropped
    {"data": value}                   a date as the portal's datepickers want it
    {"oppure": [value, default]}      the value, or the default when it is empty
    {"vuoto": value}                  true when the value is empty (for a step's "se": only on «non so»)
    {"intorno": value, "prima": "…", "dopo": "…"}   the value between two texts; empty stays empty
    {"come_frase": value}             the value with a capital first letter and a final stop
    {"senza_prefisso": value, "prefisso": "…"}      the value without its prefix (which it must have)
    {"ritocca": value, "regole": [["regex", "replacement"], …]}   the value with these replacements
    {"elenco": [["question-id", "name"], …], "prima": "…", "dopo": "…"}   the names answered Sì,
                                      as «a, b e c» between the two texts; "" when none
    {"caso": [{"quando": [gates…], "valore": value}, …, {"valore": default}]}   the first branch whose
                                      gates hold (no "quando": always); "" when none does
    {"maiuscola": value}              the value with a capital first letter (nothing else changed)
A citazione may carry the recipe's own touches (the PdM's), each optional:
    "lacune": {"a,b": value}          the brackets whose marker reads «a,b» (as written) take this value,
                                      not the answers: a bracket of several names, a text from several
                                      answers; each key must name a bracket of the quote
    "ritocchi": [["regex", "repl"], ["regex", "repl", gate]]   per paragraph, after its answers: mend
                                      what an empty bracket leaves («e;», «, misurata dalla .»)
    "unisci": [{"da": "…", "in": "…", "regole": [["regex", "repl"]], "quando": [gates…]}]   where the
                                      gates hold, the paragraph starting `da` (rules applied) is joined
                                      to the end of the one starting `in`
A gate ("quando") is a list of ["question-id", "answer"] (or ["id", ["a", "b"]]: any of them; or
["id", {"detto": true}]: any words given), and {"qualsiasi": [gates…]}: any one of them holds.
`piano check` holds every gate and every "mappa" to its question's answers (errori_gate), a data file
with "fonte" to its guide's texts word for word, and an obiettivo it adds to the guide's table row and
that row's area (errori_dati). A malformed value is refused on reading, with what is wrong.

    python3 portale/piano/formato.py esporta MODULO [--out FILE]   a Python recipe module as data
    python3 portale/piano/formato.py prova [MODULO…]               every module (or these) to data and
                                                                   back: the same plan for every answer set
"""
import json
import sys
from pathlib import Path

if __name__ == "__main__":   # run as a script: the package is its parent's
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import piano as P  # noqa: E402

FORMATO = 1
VALORI = ("frase", "citazione", "risposta", "testo", "paragrafi", "data", "oppure", "vuoto", "intorno", "come_frase",
          "senza_prefisso", "ritocca", "elenco", "caso", "maiuscola")


class NonCodificabile(Exception):
    pass


# ---------------------------------------------------------------- values the format adds

class Frase(P.Valore):
    """A text with its brackets answered: what a guide's Cella or Codice gives, written out."""
    def __init__(self, testo):
        self.testo = testo

    def valuta(self, ctx):
        return P.risolvi(self.testo, ctx)

    def __repr__(self):
        return f"Frase({self.testo[:40]!r})"


class Paragrafi_guida(P.Valore):
    """A guide's quote written out: its paragraphs, each answered; HTML (<p>) or plain lines.

    With the recipe's own touches (the PdM's, all optional):
      lacune   {"marker ids": value}: the brackets whose marker reads these ids («a,b», as written)
               take this value instead of the answers (a bracket of several names, a text built from
               several answers); every key must name a bracket of the quote
      ritocchi [(regex, replacement[, gate])]: mend what an empty bracket leaves («e;», «, misurata
               dalla .»), each paragraph, only where its gate holds
      unisci   [{"da", "in", "regole", "quando"}]: where the gates hold, the paragraph starting with
               `da` (its `regole` applied) is joined to the end of the one starting with `in`"""
    def __init__(self, paragrafi, html=True, lacune=None, ritocchi=(), unisci=()):
        self.paragrafi, self.html = list(paragrafi), html
        self.lacune = dict(lacune or {})
        self.ritocchi = [tuple(r) for r in ritocchi]
        self.unisci = [dict(u) for u in unisci]

    def valuta(self, ctx):
        if not (self.lacune or self.ritocchi or self.unisci):
            paras = [P.risolvi(p, ctx) for p in self.paragrafi]
            return "".join(f"<p>{p}</p>" for p in paras if p) if self.html else "\n".join(p for p in paras if p)
        usate = set()

        def lacuna(m):
            ids = m.group(3).strip()
            if ids not in self.lacune:
                return m.group(0)
            usate.add(ids)
            return str(P.valuta(self.lacune[ids], ctx))

        paras = []
        for p in self.paragrafi:
            p = P.risolvi(P.GAP.sub(lacuna, p), ctx)
            for r in self.ritocchi:
                if len(r) > 2 and not ctx.vale([r[2]]):
                    continue
                p = P.re.sub(r[0], r[1], p)
            p = P.pulisci(p)
            if p:
                paras.append(p)
        for ids in sorted(set(self.lacune) - usate):
            raise P.Problema(f"no bracket marked «{ids}» in the quote «{self.paragrafi[0][:40]}…»")
        for u in self.unisci:
            if not ctx.vale(u.get("quando") or []):
                continue
            i = next((k for k, p in enumerate(paras) if p.startswith(u["da"])), None)
            j = next((k for k, p in enumerate(paras) if p.startswith(u["in"])), None)
            if i is None or j is None or i == j:
                raise P.Problema(f"unisci: no paragraph starting «{u['da'] if i is None else u['in']}»")
            resto = paras[i]
            for a, b in u.get("regole", []):
                resto = P.re.sub(a, b, resto)
            paras[j] = paras[j] + " " + resto
            del paras[i]
        return "".join(f"<p>{p}</p>" for p in paras) if self.html else "\n".join(paras)


class Caso(P.Valore):
    """The value of the first branch whose gates all hold; "" when none does. A branch with no gates
    is the default (the last)."""
    def __init__(self, rami):
        self.rami = [(list(g), v) for g, v in rami]

    def valuta(self, ctx):
        for gates, v in self.rami:
            if ctx.vale(gates):
                return P.valuta(v, ctx)
        return ""


class Maiuscola(P.Valore):
    """The value with its first letter capital (nothing else changed)."""
    def __init__(self, v):
        self.v = v

    def valuta(self, ctx):
        s = str(P.valuta(self.v, ctx) or "")
        return s[:1].upper() + s[1:]


class Oppure(P.Valore):
    def __init__(self, v, altrimenti):
        self.v, self.altrimenti = v, altrimenti

    def valuta(self, ctx):
        return P.valuta(self.v, ctx) or P.valuta(self.altrimenti, ctx)


class Vuoto(P.Valore):
    def __init__(self, v):
        self.v = v

    def valuta(self, ctx):
        return not P.valuta(self.v, ctx)


class Intorno(P.Valore):
    def __init__(self, v, prima="", dopo=""):
        self.v, self.prima, self.dopo = v, prima, dopo

    def valuta(self, ctx):
        s = " ".join(str(P.valuta(self.v, ctx) or "").split())
        return f"{self.prima}{s}{self.dopo}" if s else ""


class ComeFrase(P.Valore):
    def __init__(self, v):
        self.v = v

    def valuta(self, ctx):
        s = " ".join(str(P.valuta(self.v, ctx) or "").split())
        if not s:
            return ""
        s = s[0].upper() + s[1:]
        return s if s[-1] in ".!?" else s + "."


class SenzaPrefisso(P.Valore):
    def __init__(self, v, prefisso):
        self.v, self.prefisso = v, prefisso

    def valuta(self, ctx):
        s = P.valuta(self.v, ctx)
        if not s.startswith(self.prefisso):
            raise P.Problema(f"«{s[:40]}» does not start with «{self.prefisso}»")
        return s[len(self.prefisso):]


class Ritocca(P.Valore):
    def __init__(self, v, regole):
        self.v, self.regole = v, [tuple(r) for r in regole]

    def valuta(self, ctx):
        s = P.valuta(self.v, ctx)
        for a, b in self.regole:
            s = P.re.sub(a, b, s)
        return s


class Elenco(P.Valore):
    def __init__(self, voci, prima="", dopo=""):
        self.voci, self.prima, self.dopo = [tuple(v) for v in voci], prima, dopo

    def valuta(self, ctx):
        nomi = [nome for qid, nome in self.voci if ctx.risposta(qid) == P.dm.SI]
        if not nomi:
            return ""
        return self.prima + (nomi[0] if len(nomi) == 1 else ", ".join(nomi[:-1]) + " e " + nomi[-1]) + self.dopo


class NonVuota(tuple):
    """A gate's wanted answer that holds for any words given: ["id", {"detto": true}]."""
    def __contains__(self, a):
        return bool(str(a or "").strip())


# The recipe modules' own helper values, mapped onto the format's (the migration of a school written
# in Python): by class name, (kind, its arguments as data)
def _propri(v):
    n = type(v).__name__
    if n == "SenzaAltro":
        return SenzaPrefisso(v.v, "Altro: ")
    if n == "Pulito":
        return Ritocca(v.v, [(r"\.\s*\.", ".")])
    if n == "Manca":
        return Vuoto(v.v)
    if n == "Oppure":
        return Oppure(v.v, v.altrimenti)
    if n == "Frase" and hasattr(v, "qid"):
        return ComeFrase(P.Risposta(v.qid))
    if n == "Parole":
        return Intorno(P.Risposta(v.qid), v.prima, v.dopo)
    if n == "Elenco" and type(v) is not Elenco:
        return Elenco(v.voci, v.prima, v.dopo)
    if n == "Dispersione":   # pnrr: Passo 2's first quote with the project's name and its own question
        mod = sys.modules[type(v).__module__]
        sec = P.sezione(mod.G + "#Passo 2")
        for pezzo in (mod.ESEMPIO, mod.CONTEGGI):
            if sec.count(pezzo) != 1:
                raise P.Problema(f"{mod.G}#Passo 2: «{pezzo[:40]}» is not in the section once")
        sec = sec.replace(mod.ESEMPIO, v.nome).replace(mod.CONTEGGI, f"<!--q:{v.qid}-->")
        return Paragrafi_guida(P.citazioni(sec)[0], True)
    return None


# ---------------------------------------------------------------- to data

def _dopo(sec, fonte, dopo):
    if not dopo:
        return sec
    i = sec.find(dopo)
    if i < 0:
        raise P.Problema(f"{fonte}: no «{dopo}» in the section")
    return sec[i:]


def _cella_grezza(v):
    """Cella's text before its answers (the same steps as Cella.valuta, without risolvi)."""
    for line in P.sezione(v.fonte).splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells and P.dizionario.fold(cells[0].replace("`", "")).startswith(P.dizionario.fold(v.riga)) \
                and len(cells) > v.col:
            c = cells[v.col].replace("**", "")
            c = P.re.sub(r"^>\s*", "", c)
            return c.replace("`", "")
    raise P.Problema(f"{v.fonte}: no table row «{v.riga}»")


def valore(v):
    """A value as data. Raises NonCodificabile for a value the format has no word for."""
    if v is None or isinstance(v, (str, bool, int, float)):
        return v
    if isinstance(v, Frase):
        return {"frase": v.testo}
    if isinstance(v, Paragrafi_guida):
        d = {"citazione": v.paragrafi, "html": v.html}
        if v.lacune:
            d["lacune"] = {k: valore(x) for k, x in v.lacune.items()}
        if v.ritocchi:
            d["ritocchi"] = [[r[0], r[1]] + ([gate(r[2])] if len(r) > 2 else []) for r in v.ritocchi]
        if v.unisci:
            d["unisci"] = [{"da": u["da"], "in": u["in"], "regole": [list(r) for r in u.get("regole", [])],
                            **({"quando": [gate(g) for g in u["quando"]]} if u.get("quando") else {})}
                           for u in v.unisci]
        return d
    if isinstance(v, Caso):
        return {"caso": [dict({"quando": [gate(g) for g in gs]} if gs else {}, valore=valore(x)) for gs, x in v.rami]}
    if isinstance(v, Maiuscola):
        return {"maiuscola": valore(v.v)}
    if type(v) is P.Citazione:
        qs = P.citazioni(_dopo(P.sezione(v.fonte), v.fonte, v.dopo))
        if v.n >= len(qs):
            raise P.Problema(f"{v.fonte}: no quote #{v.n}")
        return {"citazione": qs[v.n], "html": v.html}
    if type(v) is P.Codice:
        found = P.re.findall(r"`([^`]+)`", _dopo(P.sezione(v.fonte), v.fonte, v.dopo))
        if v.n >= len(found):
            raise P.Problema(f"{v.fonte}: no code text #{v.n}")
        return {"frase": " ".join(found[v.n].split())}
    if type(v) is P.Cella:
        return {"frase": _cella_grezza(v)}
    if type(v) is P.RigaRav:   # answer-free: its text or its area, as they are
        return v.valuta(None)
    if type(v) is P.Risposta:
        d = {"risposta": v.qid}
        if v.mappa is not None:
            d["mappa"] = {k: valore(x) for k, x in v.mappa.items()}
        return d
    if type(v) is P.Testo:
        return {"testo": [valore(x) for x in v.parti]}
    if type(v) is P.Paragrafi:
        return {"paragrafi": [valore(x) for x in v.parti]}
    if type(v) is P.Data:
        return {"data": valore(v.v)}
    if isinstance(v, Oppure):
        return {"oppure": [valore(v.v), valore(v.altrimenti)]}
    if isinstance(v, Vuoto):
        return {"vuoto": valore(v.v)}
    if isinstance(v, Intorno):
        return {"intorno": valore(v.v), "prima": v.prima, "dopo": v.dopo}
    if isinstance(v, ComeFrase):
        return {"come_frase": valore(v.v)}
    if isinstance(v, SenzaPrefisso):
        return {"senza_prefisso": valore(v.v), "prefisso": v.prefisso}
    if isinstance(v, Ritocca):
        return {"ritocca": valore(v.v), "regole": [list(r) for r in v.regole]}
    if isinstance(v, Elenco):
        return {"elenco": [list(x) for x in v.voci], "prima": v.prima, "dopo": v.dopo}
    proprio = _propri(v)
    if proprio is not None:
        return valore(proprio)
    raise NonCodificabile(f"{type(v).__module__}.{type(v).__name__}")


def gate(g):
    if isinstance(g, tuple) and len(g) == 2 and g[0] == "qualsiasi":
        return {"qualsiasi": [gate(x) for x in g[1]]}
    if isinstance(g, tuple) and len(g) == 2 and isinstance(g[0], str):
        qid, want = g
        if type(want).__name__ == "NonVuota":
            return [qid, {"detto": True}]
        if type(want) is tuple:
            return [qid, list(want)]
        if isinstance(want, str):
            return [qid, want]
    raise NonCodificabile(f"gate {g!r}")


def _dati(x, chiave=None):
    if chiave == "quando":
        return [gate(g) for g in x]
    if isinstance(x, P.Valore):
        return valore(x)
    if isinstance(x, dict):
        if any(k in VALORI for k in x) and chiave != "campo":
            raise NonCodificabile(f"a dict whose keys look like a value: {sorted(x)}")
        return {k: _dati(v, k) for k, v in x.items()}
    if isinstance(x, list):
        return [_dati(v) for v in x]
    if isinstance(x, tuple):
        raise NonCodificabile(f"a tuple outside a gate: {x!r}")
    if x is None or isinstance(x, (str, bool, int, float)):
        return x
    raise NonCodificabile(f"{type(x).__name__}")


# what a page, a scheda or a step holds when nothing is said: left out of the data, put back on reading
PAGINA_DEF = {"apri": None, "quando": [], "nota": "", "record": None, "nuovo": None, "modale": False,
              "chiusura": None, "dopo": False}
PASSO_DEF = {"quando": []}
VOCE_DEF = {"spunta": True, "stato": None, "approfondimento": None}


def _senza_default(d, default):
    return {k: v for k, v in d.items() if not (k in default and v == default[k] and type(v) is type(default[k]))}


def _passo_dati(p):
    d = _senza_default(_dati(p), PASSO_DEF)
    return _senza_default(d, VOCE_DEF) if d.get("fa") == "voce" else d


def _pagina_dati(p):
    d = {k: _dati(v, k) for k, v in p.items() if k not in ("modulo", "passi")}
    d["passi"] = [_passo_dati(x) for x in p["passi"]]
    if "scheda" in p:   # its title as written (the value of its titolo step), not a recipe's repr
        t = next((x["valore"] for x in d["passi"] if x.get("campo", {}).get("n") == "titolo"), d.get("titolo"))
        d["titolo"] = t["frase"] if isinstance(t, dict) and "frase" in t else t
    return _senza_default(d, PAGINA_DEF)


def esporta(mod):
    """A recipe module (or anything with PAGINE / NIENTE / TRATTENUTI) as data."""
    pagine = [_pagina_dati(p) for p in getattr(mod, "PAGINE", [])]
    return {"formato": FORMATO, "pagine": pagine, "niente": dict(getattr(mod, "NIENTE", {})),
            "trattenuti": [dict(t) for t in getattr(mod, "TRATTENUTI", [])]}


# ---------------------------------------------------------------- from data

def da_valore(x):
    if isinstance(x, dict) and any(k in VALORI for k in x):
        k = next(k for k in VALORI if k in x)
        if k == "frase":
            return Frase(x["frase"])
        if k == "citazione":
            extra = set(x) - {"citazione", "html", "lacune", "ritocchi", "unisci"}
            if extra:
                raise ValueError(f"citazione: unknown keys {sorted(extra)}")
            if not isinstance(x["citazione"], list) or not all(isinstance(p, str) for p in x["citazione"]):
                raise ValueError("citazione: a list of paragraphs (strings)")
            lacune = x.get("lacune", {})
            if not isinstance(lacune, dict):
                raise ValueError("citazione: lacune is {\"marker ids\": value}")
            ritocchi = []
            for r in _lista(x.get("ritocchi", []), "citazione: ritocchi"):
                if not isinstance(r, list) or len(r) not in (2, 3):
                    raise ValueError(f"citazione: a ritocco is [regex, replacement] or [regex, replacement, gate], not {r!r}")
                ritocchi.append(tuple(_regola(r[:2], "ritocco")) + ((da_gate(r[2]),) if len(r) > 2 else ()))
            unisci = []
            for u in _lista(x.get("unisci", []), "citazione: unisci"):
                if not isinstance(u, dict) or set(u) - {"da", "in", "regole", "quando"} or not {"da", "in"} <= set(u) \
                        or not all(isinstance(u[c], str) and u[c] for c in ("da", "in")):
                    raise ValueError(f"unisci: {u!r} (it takes da and in, the paragraphs' first words, then regole, quando)")
                unisci.append(dict(u, regole=[_regola(r, "unisci") for r in _lista(u.get("regole", []), "unisci: regole")],
                                   quando=_gates(u.get("quando", []), "unisci")))
            return Paragrafi_guida(x["citazione"], x.get("html", True), {a: da_valore(v) for a, v in lacune.items()},
                                   ritocchi, unisci)
        if k == "caso":
            rami = []
            for i, r in enumerate(_lista(x["caso"], "caso")):
                if not isinstance(r, dict) or set(r) - {"quando", "valore"} or "valore" not in r:
                    raise ValueError(f"caso: a branch is {{\"quando\": [gates], \"valore\": value}}, not {r!r}")
                gates = _gates(r.get("quando", []), "caso")
                if not gates and i != len(x["caso"]) - 1:
                    raise ValueError("caso: a branch with no gates (the default) must be the last")
                rami.append((gates, da_valore(r["valore"])))
            if not rami:
                raise ValueError("caso: no branch")
            return Caso(rami)
        if k == "maiuscola":
            return Maiuscola(da_valore(x["maiuscola"]))
        if k == "risposta":
            m = x.get("mappa")
            return P.Risposta(x["risposta"], None if m is None else {a: da_valore(v) for a, v in m.items()})
        if k == "testo":
            return P.Testo(*[da_valore(v) for v in x["testo"]])
        if k == "paragrafi":
            return P.Paragrafi(*[da_valore(v) for v in x["paragrafi"]])
        if k == "data":
            return P.Data(da_valore(x["data"]))
        if k == "oppure":
            return Oppure(*[da_valore(v) for v in x["oppure"]])
        if k == "vuoto":
            return Vuoto(da_valore(x["vuoto"]))
        if k == "intorno":
            return Intorno(da_valore(x["intorno"]), x.get("prima", ""), x.get("dopo", ""))
        if k == "come_frase":
            return ComeFrase(da_valore(x["come_frase"]))
        if k == "senza_prefisso":
            return SenzaPrefisso(da_valore(x["senza_prefisso"]), x["prefisso"])
        if k == "ritocca":
            return Ritocca(da_valore(x["ritocca"]), [_regola(r, "ritocca") for r in _lista(x["regole"], "ritocca: regole")])
        if k == "elenco":
            return Elenco(x["elenco"], x.get("prima", ""), x.get("dopo", ""))
    if isinstance(x, list):
        return [da_valore(v) for v in x]
    if isinstance(x, dict):
        return {k: da_valore(v) for k, v in x.items()}
    return x


def _lista(x, dove):
    if not isinstance(x, list):
        raise ValueError(f"{dove}: a list, not {x!r}")
    return x


def _regola(r, dove):
    """[regex, replacement], the regex compiled here: a bad one is refused on reading, not at genera."""
    if not isinstance(r, list) or len(r) != 2 or not all(isinstance(c, str) for c in r):
        raise ValueError(f"{dove}: a rule is [regex, replacement], not {r!r}")
    try:
        P.re.compile(r[0])
    except P.re.error as e:
        raise ValueError(f"{dove}: «{r[0]}» is no regex ({e})") from None
    return list(r)


def _gates(gs, dove):
    return [da_gate(g) for g in _lista(gs, f"{dove}: quando")]


def da_gate(g):
    if isinstance(g, dict) and set(g) == {"qualsiasi"}:
        return ("qualsiasi", tuple(da_gate(x) for x in _lista(g["qualsiasi"], "qualsiasi")))
    if isinstance(g, list) and len(g) == 2 and isinstance(g[0], str):
        if g[1] == {"detto": True}:
            return (g[0], NonVuota())
        if isinstance(g[1], str):
            return (g[0], g[1])
        if isinstance(g[1], list) and g[1] and all(isinstance(a, str) for a in g[1]):
            return (g[0], tuple(g[1]))
    raise ValueError(f"not a gate: {g!r} (a gate is [\"id\", \"answer\"] or {{\"qualsiasi\": [...]}})")


def _da(x, chiave=None):
    if chiave == "quando":
        return _gates(x or [], "quando")
    if isinstance(x, dict) and any(k in VALORI for k in x) and chiave != "campo":
        return da_valore(x)
    if isinstance(x, dict):
        return {k: _da(v, k) for k, v in x.items()}
    if isinstance(x, list):
        return [_da(v) for v in x]
    return x


SCHEDA_ARGS = ("pagina", "voce", "titolo", "classe", "destinatari", "descrizione", "risultati", "obiettivi",
               "coppie", "pdm", "fondi", "fondo_altro", "rete", "materiali", "professionali", "quando", "nota")
PAGINA_ARGS = ("chiave", "passi", "apri", "quando", "nota", "record", "nuovo", "modale", "chiusura", "dopo")


def _passo(p):
    d = {k: _da(v, k) for k, v in p.items()}
    if d.get("fa") == "voce":   # voce()'s keys, in its order, then any other
        ordine = ("voce", "fa", "spunta", "stato", "approfondimento", "quando")
        return dict({k: d.get(k, dict(VOCE_DEF, **PASSO_DEF).get(k)) for k in ordine}, **d)
    return dict(d, quando=d.get("quando", []))


def pagina(d):
    """One page or scheda of a data file, as the recipe dict a module's PAGINE holds."""
    if "passi" in d:
        d = dict(d, passi=[_passo(x) for x in d["passi"]])
    if d.get("tipo") == "scheda":
        extra = set(d) - set(SCHEDA_ARGS) - {"tipo"}
        if extra:
            raise ValueError(f"scheda «{d.get('titolo')}»: unknown keys {sorted(extra)}")
        return P.Scheda(**{k: _da(v, k) for k, v in d.items() if k != "tipo"})
    if "scheda" in d:   # already expanded (esporta)
        return dict({"apri": None, "quando": [], "nota": ""},
                    **{k: (v if k == "passi" else _da(v, k)) for k, v in d.items()})
    extra = set(d) - set(PAGINA_ARGS)
    if extra:
        raise ValueError(f"page {d.get('chiave')}: unknown keys {sorted(extra)}")
    args = {k: (v if k == "passi" else _da(v, k)) for k, v in d.items()}
    return P.Pagina(args.pop("chiave"), args.pop("passi"), **args)


def _piatto(s):
    """A text as compared with its guide: no markdown marks, quote marks or line breaks."""
    s = P.re.sub(r"(?m)^\s*>\s?", "", s)
    s = s.replace("**", "").replace("`", "")
    return " ".join(s.split())


def _testi(x):
    """Every guide text a data value holds: its frase strings and citazione paragraphs."""
    if isinstance(x, dict):
        if "frase" in x and isinstance(x["frase"], str):
            yield x["frase"]
        if x.get("fa") == "obiettivo" and isinstance(x.get("valore"), str):   # an obiettivo the plan adds: the guide's table row
            yield x["valore"]
        if "citazione" in x:
            yield from x["citazione"]
        for v in x.values():
            if isinstance(v, (dict, list)):
                yield from _testi(v)
    elif isinstance(x, list):
        for v in x:
            yield from _testi(v)


def errori_dati():
    """A data file that names its guide (`fonte`) must hold that guide's texts, word for word: a text
    the guide no longer has means the guide moved and the data file did not follow."""
    out = []
    for nome, mod in P.moduli():
        if not isinstance(mod, Modulo) or not mod.fonte:
            continue
        guida = P.dizionario.resolve(mod.fonte)
        if not guida:
            out.append(f"piano/{nome}.json: its fonte {mod.fonte} is no guide")
            continue
        testo = guida.read_text()
        out += errori_obiettivi(nome, mod, testo)
        piatta = _piatto(testo)
        for s in _testi(mod.dati.get("pagine", [])):
            if _piatto(s) not in piatta:
                out.append(f"piano/{nome}.json: «{_piatto(s)[:70]}» is not in {mod.fonte} (the guide moved: "
                           f"write the data file again, piano/formato.py esporta)")
    return out


def _righe_obiettivi(testo):
    """{obiettivo text: {area code}} of a guide's obiettivi tables (| Area | Obiettivo … |), as
    piano.RigaRav reads a row: its text without bold and backticks, its area by AREE_RAV."""
    out = {}
    for line in testo.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.startswith("|") else []
        if len(cells) > 1 and cells[0] in P.AREE_RAV:
            out.setdefault(cells[1].replace("**", "").replace("`", ""), set()).add(P.AREE_RAV[cells[0]])
    return out


def _obiettivi(x):
    """The `"fa": "obiettivo"` steps of a data file's pages."""
    if isinstance(x, dict):
        if x.get("fa") == "obiettivo":
            yield x
        for v in x.values():
            yield from _obiettivi(v)
    elif isinstance(x, list):
        for v in x:
            yield from _obiettivi(v)


def errori_obiettivi(nome, mod, testo):
    """An obiettivo the plan adds must be a row of the guide's obiettivi tables, word for word, and its
    area code that row's area: the run adds it under that area."""
    righe = _righe_obiettivi(testo)
    out = []
    for p in _obiettivi(mod.dati.get("pagine", [])):
        v, area = p.get("valore"), p.get("area")
        if not isinstance(v, str) or v not in righe:
            continue   # not a row: errori_dati says the text is not in the guide (or it is an answer)
        if area not in righe[v]:
            out.append(f"piano/{nome}.json: obiettivo «{v[:50]}» has area {area!r}, the guide's table "
                       f"{' / '.join(sorted(righe[v]))} (AREE_RAV)")
    return out


def _gate_errori(g, qs, dove):
    if isinstance(g, tuple) and len(g) == 2 and g[0] == "qualsiasi":
        return [e for x in g[1] for e in _gate_errori(x, qs, dove)]
    qid, want = g
    q = qs.get(qid)
    if q is None:
        return [f"{dove}: a gate on «{qid}», no such question"]
    if isinstance(want, NonVuota) or q["tipo"] == P.dm.TESTO:
        return []
    valide = set(P.dm.opzioni_di(q)) | {""}
    return [f"{dove}: a gate wants «{w}» of {qid}, not one of its answers ({' / '.join(P.dm.opzioni_di(q))})"
            for w in (want if isinstance(want, tuple) else (want,)) if w not in valide]


def _valori_gate(v, qs, dove, visti):
    """The gates and answer maps inside a value (caso, a citazione's ritocchi and unisci, a risposta's
    mappa), whatever holds it: a recipe module's own values are walked through their attributes."""
    if id(v) in visti:
        return []
    visti.add(id(v))
    out = []
    if isinstance(v, Caso):
        for gs, _ in v.rami:
            out += [e for g in gs for e in _gate_errori(g, qs, dove)]
    if isinstance(v, Paragrafi_guida):
        out += [e for r in v.ritocchi if len(r) > 2 for e in _gate_errori(r[2], qs, dove)]
        out += [e for u in v.unisci for g in u.get("quando") or [] for e in _gate_errori(g, qs, dove)]
    if type(v) is P.Risposta:
        q = qs.get(v.qid)
        if q is None:
            out.append(f"{dove}: an answer to «{v.qid}», no such question")
        elif v.mappa is not None and q["tipo"] != P.dm.TESTO:
            valide = set(P.dm.opzioni_di(q)) | {""}
            out += [f"{dove}: an answer map's «{k}» is not one of {v.qid}'s answers" for k in v.mappa if k not in valide]
    if isinstance(v, P.Valore):
        for x in vars(v).values():
            out += _valori_gate(x, qs, dove, visti)
    elif isinstance(v, dict):
        for x in v.values():
            out += _valori_gate(x, qs, dove, visti)
    elif isinstance(v, (list, tuple)):
        for x in v:
            out += _valori_gate(x, qs, dove, visti)
    return out


def errori_gate():
    """Every gate of every recipe (a page's, a step's, a value's) and every answer map names a question
    and wants one of its answers: a gate on an answer the question can't have never holds, and nothing
    else would say so (an option reworded in domande/ leaves the recipe's copy behind)."""
    qs = {q["id"]: q for q in P.dm.tutte()}
    out = []
    for nome, mod in P.moduli():
        for pg in getattr(mod, "PAGINE", []):
            dove = f"piano/{nome} {pg['chiave']}" + (f" «{pg['titolo']}»" if pg.get("scheda") else "")
            out += [e for g in pg.get("quando") or [] for e in _gate_errori(g, qs, dove)]
            for i, p in enumerate(pg["passi"]):
                out += [e for g in p.get("quando") or [] for e in _gate_errori(g, qs, f"{dove} step {i}")]
                out += _valori_gate({k: v for k, v in p.items() if k != "quando"}, qs, f"{dove} step {i}", set())
    return sorted(set(out), key=out.index)


class Modulo:
    """A data file, read as a recipe module is (PAGINE, NIENTE, TRATTENUTI)."""
    def __init__(self, path):
        try:
            d = json.loads(Path(path).read_text())
        except ValueError as e:
            raise ValueError(f"{path}: not JSON ({e})") from None
        if not isinstance(d, dict):
            raise ValueError(f"{path}: not a JSON object")
        if d.get("formato") != FORMATO:
            raise ValueError(f"{path}: formato {d.get('formato')!r}, this engine reads {FORMATO}")
        self.path = Path(path)
        self.dati = d
        self.fonte = d.get("fonte")
        self.PAGINE = [pagina(p) for p in d.get("pagine", [])]
        self.NIENTE = dict(d.get("niente", {}))
        self.TRATTENUTI = [P.Trattenuto(**t) for t in d.get("trattenuti", [])]


# ---------------------------------------------------------------- the proof: to data and back

def andata_ritorno(nomi=None):
    """{module: problem} for the modules that can't go to data, and the modules, round-tripped, as
    {name: Modulo-like}. Each converted module goes through JSON text and back."""
    import tempfile
    fuori, dentro = {}, {}
    for nome, mod in P.moduli():
        if nomi and nome not in nomi:
            continue
        if isinstance(mod, Modulo):
            dentro[nome] = mod
            continue
        try:
            dati = esporta(mod)
        except (NonCodificabile, P.Problema) as e:
            fuori[nome] = str(e)
            continue
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(dati, f, ensure_ascii=False)
        dentro[nome] = Modulo(f.name)
        Path(f.name).unlink()
    return fuori, dentro


def stessi_piani(dentro, risposte_set):
    """[(answers' name, problem)] where the plan with the modules from data differs from the plan
    with the Python ones (the same problems, the same pages, byte for byte)."""
    originali = P.moduli
    diversi = []
    for nome, r in risposte_set:
        a, pa = P.genera(r)
        P.moduli = lambda: [(n, dentro.get(n, m)) for n, m in originali()]
        try:
            b, pb = P.genera(r)
        finally:
            P.moduli = originali
        ja = json.dumps(a, ensure_ascii=False)   # byte for byte: the key order too
        jb = json.dumps(b, ensure_ascii=False)
        if ja != jb or pa != pb:
            diversi.append((nome, P.diff(a or {"pagine": []}, b or {"pagine": []}) if ja != jb else pb[:5]))
    return diversi


def risposte_di_prova():
    """The answer sets the rehearsals use: all «non so», made up, all Sì, all No."""
    dm = P.dm
    qs = dm.tutte()
    tutti = lambda v: {q["id"]: v for q in qs if q["tipo"] == dm.SI_NO}   # noqa: E731
    return [("non so", {}), ("inventate", dm.inventate()), ("tutti sì", tutti(dm.SI)), ("tutti no", tutti(dm.NO))]


def testo_json(x, rientro=0, largo=110):
    """JSON as a person reads it: what fits on a line stays on one."""
    s = json.dumps(x, ensure_ascii=False)
    if len(s) + rientro <= largo or not isinstance(x, (dict, list)) or not x:
        return s
    pad = " " * (rientro + 1)
    if isinstance(x, list):
        return "[\n" + ",\n".join(pad + testo_json(v, rientro + 1, largo) for v in x) + "\n" + " " * rientro + "]"
    return ("{\n" + ",\n".join(f"{pad}{json.dumps(k, ensure_ascii=False)}: {testo_json(v, rientro + 1, largo)}"
                                 for k, v in x.items()) + "\n" + " " * rientro + "}")


def main(argv):
    if argv[:1] == ["esporta"] and len(argv) >= 2:
        mod = dict(P.moduli()).get(argv[1])
        if mod is None:
            sys.exit(f"no recipe module «{argv[1]}»")
        testo = testo_json(esporta(mod)) + "\n"
        if "--out" in argv:
            Path(argv[argv.index("--out") + 1]).write_text(testo)
        else:
            sys.stdout.write(testo)
        return
    if argv[:1] == ["prova"]:
        fuori, dentro = andata_ritorno(argv[1:] or None)
        for n, e in sorted(fuori.items()):
            print(f"  not yet in the format: {n} ({e})")
        diversi = stessi_piani(dentro, risposte_di_prova())
        for nome, d in diversi:
            print(f"  DIFFERENT with «{nome}»: {d}")
        print(f"{len(dentro)} module(s) to data and back, {len(fuori)} not yet: "
              + ("the same plan for every answer set" if not diversi else f"{len(diversi)} answer set(s) differ"))
        sys.exit(1 if diversi else 0)
    sys.exit(__doc__)


if __name__ == "__main__":   # as the package's module, so its classes are the ones piano.moduli() makes
    from piano import formato
    formato.main(sys.argv[1:])
