"""The questions as data: a school's domande/ folder may hold `<nome>.json` beside (or instead of)
`<nome>.py`, read by `domande.moduli()` in the same name order (piano/formato.py is the same for the
recipes). What discovery writes for a new school: no Python per school.

    {"formato": 1, "ordine": 50, "nota": "…",
     "domande": [{"id", "domanda", "tipo", "opzioni", "non_so", "quando", "esempio", "nota",
                  "forma", "massimo"}, …]}

A question is Q()'s arguments (domande/__init__.py says what each means); only "id" and "domanda" are
required, "tipo" is "si_no" (the default), "scelta" or "testo". A gate ("quando") is a list of
["question-id", "answer"] or ["id", ["a", "b"]] (any of them).

    python3 portale/domande/formato.py esporta MODULO [--out FILE]   a Python question module as data
    python3 portale/domande/formato.py prova                         every module to data and back: the
                                                                      same questions, the same plan
"""
import json
import sys
import tempfile
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import domande as D  # noqa: E402

FORMATO = 1
CAMPI = ("id", "domanda", "tipo", "opzioni", "non_so", "quando", "esempio", "nota", "forma", "massimo")


class NonCodificabile(Exception):
    pass


def _gate(g):
    if isinstance(g, tuple) and len(g) == 2 and isinstance(g[0], str):
        return [g[0], list(g[1]) if isinstance(g[1], tuple) else g[1]]
    raise NonCodificabile(f"gate {g!r}")


def _da_gate(g):
    if isinstance(g, list) and len(g) == 2 and isinstance(g[0], str):
        return (g[0], tuple(g[1]) if isinstance(g[1], list) else g[1])
    raise ValueError(f"not a gate: {g!r} (a gate is [\"id\", \"answer\"])")


def domanda_dati(q):
    """One question as data, without what Q() would put back on its own."""
    base = dict(D.Q(q["id"], q["domanda"]), non_so=D.Q(q["id"], q["domanda"], q["tipo"])["non_so"])
    out = {}
    for k in CAMPI:
        v = q[k]
        if k == "quando":
            v = [_gate(g) for g in v]
        if k in ("id", "domanda") or v != (base[k] if k != "quando" else []):
            out[k] = v
    return out


def esporta(mod):
    d = {"formato": FORMATO}
    if hasattr(mod, "ORDINE"):
        d["ordine"] = mod.ORDINE
    d["domande"] = [domanda_dati(q) for q in getattr(mod, "DOMANDE", [])]
    return d


def domanda(d):
    extra = set(d) - set(CAMPI)
    if extra:
        raise ValueError(f"question {d.get('id')}: unknown keys {sorted(extra)}")
    args = dict(d)
    if args.get("quando"):
        args["quando"] = [_da_gate(g) for g in args["quando"]]
    tipo = args.get("tipo", D.SI_NO)
    if tipo not in D.TIPI:
        raise ValueError(f"question {d.get('id')}: tipo «{tipo}» is none of {', '.join(D.TIPI)}")
    return D.Q(**args)


class Modulo:
    """A data file, read as a question module is (DOMANDE, ORDINE, its name)."""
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
        self.__name__ = f"domande.{self.path.stem}"
        if "ordine" in d:
            self.ORDINE = d["ordine"]
        self.DOMANDE = [domanda(q) for q in d.get("domande", [])]


# ---------------------------------------------------------------- the proof

def andata_ritorno():
    """({name: problem} not convertible, {name: Modulo} round-tripped through JSON text)."""
    fuori, dentro = {}, {}
    for mod in D.moduli():
        nome = mod.__name__.split(".")[-1]
        if isinstance(mod, Modulo):
            dentro[nome] = mod
            continue
        try:
            dati = esporta(mod)
        except NonCodificabile as e:
            fuori[nome] = str(e)
            continue
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(dati, f, ensure_ascii=False)
        dentro[nome] = Modulo(f.name)
        dentro[nome].__name__ = mod.__name__
        Path(f.name).unlink()
    return fuori, dentro


def stessi(dentro):
    """[what differs] between the questions (and the plans for every answer set) with the Python
    modules and with the modules from data."""
    import piano as P
    from piano import formato as PF
    originali = D.moduli
    con_dati = lambda: [dentro.get(m.__name__.split(".")[-1], m) for m in originali()]   # noqa: E731
    a = D.tutte()
    D.moduli = con_dati
    try:
        b = D.tutte()
    finally:
        D.moduli = originali
    diversi = [] if json.dumps(a, ensure_ascii=False) == json.dumps(b, ensure_ascii=False) else ["the questions"]
    for nome, r in PF.risposte_di_prova():
        pa = P.genera(r)
        D.moduli = con_dati
        try:
            pb = P.genera(r)
        finally:
            D.moduli = originali
        if json.dumps(pa, ensure_ascii=False) != json.dumps(pb, ensure_ascii=False):
            diversi.append(f"the plan with «{nome}»")
    return diversi


def main(argv):
    if argv[:1] == ["esporta"] and len(argv) >= 2:
        mod = next((m for m in D.moduli() if m.__name__.split(".")[-1] == argv[1]), None)
        if mod is None:
            sys.exit(f"no question module «{argv[1]}»")
        from piano.formato import testo_json
        testo = testo_json(esporta(mod)) + "\n"
        if "--out" in argv:
            Path(argv[argv.index("--out") + 1]).write_text(testo)
        else:
            sys.stdout.write(testo)
        return
    if argv[:1] == ["prova"]:
        fuori, dentro = andata_ritorno()
        for n, e in sorted(fuori.items()):
            print(f"  not yet in the format: {n} ({e})")
        diversi = stessi(dentro)
        for d in diversi:
            print(f"  DIFFERENT: {d}")
        print(f"{len(dentro)} module(s) to data and back, {len(fuori)} not yet: "
              + ("the same questions and plans" if not diversi else f"{len(diversi)} difference(s)"))
        sys.exit(1 if diversi else 0)
    sys.exit(__doc__)


if __name__ == "__main__":   # as the package's module, so its classes are the ones domande.moduli() makes
    from domande import formato
    formato.main(sys.argv[1:])
