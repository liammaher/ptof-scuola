#!/usr/bin/env python3
"""The dictionary as data: a school's tables (dizionario.py says what each means) written as JSON, no
Python per school. A school's portale/ holds `dizionario_scuola.json` (or, written before this format,
`dizionario_scuola.py`; both at once is an error). What discovery writes for a new school, and what
Claude adds to page by page as it drafts the guides (portale/bozza.py).

    {"formato": 1, "nota": "…",
     "dizionario":    {"page key": [entry, …]},
     "voci_guida":    {"page key": ["guide.md#heading", "num" | "itz" | "voce" | "tabella"]},
     "allegati":      {"page key": [["file attached now, or \"\"", state, why], …]},
     "salva":         {"page key, or «page @ opener»": [["start of the message", "fonte", "a word it holds"], …]},
     "non_provabili": {"page key": {"field, l:label, or *": "why the bench never tries it"}}}

An entry is E()'s arguments: {"campo", "fa", "fonte"} and, when needed, "nota", "testi", "scelte".
    testi   "quote", "code", a regex (its first group that matched is the text), or a list of them
    scelte  a regex (as testi), "per riga", or a list of: {"riga": "label", "salta": [names]},
            {"colonna": "heading", "salta": […]}, {"griglia": true, "salta": […]}
A state of `allegati` is vuoto | resta | citato | vecchio | tenuto; for citato, why is
["guide.md#heading", "a word it holds"].

    python3 portale/dizionario_formato.py esporta [--out FILE]   the school's Python tables as data
    python3 portale/dizionario_formato.py prova                  to data and back: the same tables
"""
import json
import sys
from pathlib import Path

FORMATO = 1
TABELLE = ("DIZIONARIO", "VOCI_GUIDA", "ALLEGATI", "SALVA", "NON_PROVABILI")
CHIAVI = {"DIZIONARIO": "dizionario", "VOCI_GUIDA": "voci_guida", "ALLEGATI": "allegati", "SALVA": "salva",
          "NON_PROVABILI": "non_provabili"}
VOCE = ("campo", "fa", "fonte", "nota", "testi", "scelte")
MODI = ("riga", "colonna", "griglia")


class Errore(ValueError):
    pass


# ---------------------------------------------------------------- Python → data

def _scelta_dati(spec):
    if isinstance(spec, str):
        return spec
    modo, testa, salta = spec
    out = {modo: True if modo == "griglia" else testa}
    if salta:
        out["salta"] = list(salta)
    return out


def voce_dati(e):
    out = {k: e[k] for k in ("campo", "fa", "fonte")}
    if e.get("nota"):
        out["nota"] = e["nota"]
    if e.get("testi") is not None:
        out["testi"] = e["testi"]
    s = e.get("scelte")
    if s is not None:
        out["scelte"] = [_scelta_dati(x) for x in s] if isinstance(s, list) else _scelta_dati(s)
    return out


def dati(tabelle):
    """{DIZIONARIO: …, …} (a module's tables) → the JSON document."""
    return {"formato": FORMATO,
            "nota": "This school's tables for the dictionary (portale/dizionario.py says what each means; "
                    "portale/dizionario_formato.py says how they are written).",
            "dizionario": {k: [voce_dati(e) for e in v] for k, v in tabelle["DIZIONARIO"].items()},
            "voci_guida": {k: list(v) for k, v in tabelle["VOCI_GUIDA"].items()},
            "allegati": {k: [[n, s, list(p) if isinstance(p, tuple) else p] for n, s, p in v]
                         for k, v in tabelle["ALLEGATI"].items()},
            "salva": {k: [list(x) for x in v] for k, v in tabelle["SALVA"].items()},
            "non_provabili": {k: dict(v) for k, v in tabelle["NON_PROVABILI"].items()}}


# ---------------------------------------------------------------- data → Python

def _scelta(spec, dove):
    if isinstance(spec, str):
        return spec
    if not isinstance(spec, dict):
        raise Errore(f"{dove}: a choice is a regex, \"per riga\" or {{\"riga\"|\"colonna\"|\"griglia\": …}}")
    modi = [m for m in MODI if m in spec]
    extra = set(spec) - set(MODI) - {"salta"}
    if len(modi) != 1 or extra:
        raise Errore(f"{dove}: one of {', '.join(MODI)}, and only \"salta\" beside it ({sorted(spec)})")
    modo = modi[0]
    testa = "" if modo == "griglia" else spec[modo]
    if modo != "griglia" and not isinstance(testa, str):
        raise Errore(f"{dove}: \"{modo}\" is the row's label or the column's heading")
    return (modo, testa, tuple(spec.get("salta", [])))


def voce(d, dove):
    if not isinstance(d, dict):
        raise Errore(f"{dove}: an entry is an object")
    extra = set(d) - set(VOCE)
    mancano = [k for k in ("campo", "fa", "fonte") if not isinstance(d.get(k), str)]
    if extra or mancano:
        raise Errore(f"{dove}: unknown {sorted(extra)}" if extra else f"{dove}: needs {', '.join(mancano)}")
    t = d.get("testi")
    if t is not None and not (isinstance(t, str) or (isinstance(t, list) and all(isinstance(x, str) for x in t))):
        raise Errore(f"{dove}: testi is \"quote\", \"code\", a regex or a list of regexes")
    s = d.get("scelte")
    if s is not None:
        s = [_scelta(x, dove) for x in s] if isinstance(s, list) else _scelta(s, dove)
    return {"campo": d["campo"], "fa": d["fa"], "fonte": d["fonte"], "nota": d.get("nota", ""), "testi": t, "scelte": s}


def tabelle(doc, nome="dizionario_scuola.json"):
    """The JSON document → {DIZIONARIO: …, …}, as a dizionario_scuola.py would define them."""
    if not isinstance(doc, dict) or doc.get("formato") != FORMATO:
        raise Errore(f"{nome}: not a dictionary of format {FORMATO} ({{\"formato\": {FORMATO}, …}})")
    extra = set(doc) - set(CHIAVI.values()) - {"formato", "nota"}
    if extra:
        raise Errore(f"{nome}: unknown {sorted(extra)}")
    out = {}
    for T, k in CHIAVI.items():
        v = doc.get(k, {})
        if not isinstance(v, dict):
            raise Errore(f"{nome}: \"{k}\" is an object by page")
        out[T] = v
    out["DIZIONARIO"] = {k: [voce(e, f"{nome} dizionario {k} #{i + 1}") for i, e in enumerate(v)]
                         for k, v in out["DIZIONARIO"].items()}
    for k, v in out["VOCI_GUIDA"].items():
        if not (isinstance(v, list) and len(v) == 2 and all(isinstance(x, str) for x in v)):
            raise Errore(f"{nome}: voci_guida {k} is [\"guide.md#heading\", mode]")
    out["VOCI_GUIDA"] = {k: tuple(v) for k, v in out["VOCI_GUIDA"].items()}
    allegati = {}
    for k, v in out["ALLEGATI"].items():
        righe = []
        for i, x in enumerate(v):
            if not (isinstance(x, list) and len(x) == 3):
                raise Errore(f"{nome}: allegati {k} #{i + 1} is [file, state, why]")
            righe.append((x[0], x[1], tuple(x[2]) if isinstance(x[2], list) else x[2]))
        allegati[k] = righe
    out["ALLEGATI"] = allegati
    for k, v in out["SALVA"].items():
        if not all(isinstance(x, list) and len(x) == 3 for x in v):
            raise Errore(f"{nome}: salva {k}: each is [message, fonte, word]")
    out["SALVA"] = {k: [tuple(x) for x in v] for k, v in out["SALVA"].items()}
    for k, v in out["NON_PROVABILI"].items():
        if not (isinstance(v, dict) and all(isinstance(x, str) for x in v.values())):
            raise Errore(f"{nome}: non_provabili {k} is {{field: why}}")
    return out


def carica(path):
    path = Path(path)
    try:
        doc = json.loads(path.read_text())
    except json.JSONDecodeError as e:
        raise Errore(f"{path.name}: not JSON ({e})") from None
    return tabelle(doc, path.name)


# ---------------------------------------------------------------- writing and the round trip

def testo_json(x, rientro=0, largo=110):
    """JSON as a person reads it: what fits on a line stays on one (piano/formato.py's)."""
    s = json.dumps(x, ensure_ascii=False)
    if len(s) + rientro <= largo or not isinstance(x, (dict, list)) or not x:
        return s
    pad = " " * (rientro + 1)
    if isinstance(x, list):
        return "[\n" + ",\n".join(pad + testo_json(v, rientro + 1, largo) for v in x) + "\n" + " " * rientro + "]"
    return ("{\n" + ",\n".join(f"{pad}{json.dumps(k, ensure_ascii=False)}: {testo_json(v, rientro + 1, largo)}"
                                 for k, v in x.items()) + "\n" + " " * rientro + "}")


def scrivi(doc):
    return testo_json(doc) + "\n"


def delle_tabelle(mod):
    return {T: getattr(mod, T) for T in TABELLE}


def prova(t):
    """The tables to data and back: [] when every table comes back equal (types too: tuples stay tuples)."""
    indietro = tabelle(json.loads(scrivi(dati(t))))
    return [T for T in TABELLE if repr(indietro[T]) != repr(t[T])]


def main(argv):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import dizionario
    t = {T: getattr(dizionario, T) for T in TABELLE}
    if argv[:1] == ["esporta"]:
        testo = scrivi(dati(t))
        if "--out" in argv:
            Path(argv[argv.index("--out") + 1]).write_text(testo)
        else:
            sys.stdout.write(testo)
    elif argv[:1] == ["prova"]:
        diversi = prova(t)
        n = sum(len(v) for v in t["DIZIONARIO"].values())
        print(f"{n} entries on {len(t['DIZIONARIO'])} pages to data and back: "
              + ("the same tables" if not diversi else "DIFFERENT: " + ", ".join(diversi)))
        sys.exit(1 if diversi else 0)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
