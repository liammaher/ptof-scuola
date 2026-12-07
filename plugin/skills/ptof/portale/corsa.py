#!/usr/bin/env python3
"""the head teacher's run, entry by entry: impresa-in-un-minuto's runs.json, for the PTOF. Each entry of the
plan (a page, a record, a scheda attività) is done once: the run record says which are done, so a
run stopped anywhere (Sessione scaduta, the app closed, the next day) goes on from where it was.

States of an entry, in order:
    deriva      the drift gate failed: the portal's form is not the catalogue's. Not filled; the
                run stops there (the maintainer re-maps the page)
    errore      applica or Salva failed (the message is kept); tried again on the next run
    salvata     Salva sent (SIDI.salvati() lists it)
    verificata  read back on a fresh load after Salva, every value there: done

The Pubblica entry (chiusura "pubblica", last): salvata once COMPILA.pubblica sent, after their «sì»
in the chat; verificata when, on a fresh load, COMPILA.statoPiano() says PUBBLICATO. `prossima`
never gives it while any other entry is not verificata.

    python3 portale/corsa.py prossima PIANO CORSA     the next entry to do, as JSON (its passi are
                                                     what COMPILA.applica takes), or "fatto"
    python3 portale/corsa.py segna CORSA NOME STATO [NOTA]
    python3 portale/corsa.py stato PIANO CORSA        the scoreboard: done, left, failed, by area
    python3 portale/corsa.py nota PIANO CORSA "COSA" [--fase N] < OUTPUT
                                                     the note for the maintainer when the run stops (impresa's
                                                     problem report): nota-<date>.md in their folder
    python3 portale/corsa.py cartella                is this their PTOF folder? «cartella: ok …», or
                                                     «cartella: vuota …» (the wrong-folder guard)

CORSA is a JSON file in their working folder (it names pages and states, never their answers).
"""
import json
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path

STATI = ("deriva", "errore", "salvata", "verificata")


def nome(e):
    """An entry's name: its page key, and the record, scheda or new record it is. A new record is named
    by its title: an answer changed between two runs drops or adds one without moving the others' names
    (by order alone, a dropped first one would hand its «verificata» to the second)."""
    nuovo = (f" (nuovo «{e['ritrova']['titolo']}»)" if e.get("ritrova") else " (nuovo)") if e.get("nuovo") else ""
    return e["chiave"] + (f" scheda «{e['titolo']}»" if e.get("scheda") else f" «{e['record']}»" if e.get("record")
                          else nuovo or (f" ({CHIUSURA[e['chiusura']]})" if e.get("chiusura") else ""))


CHIUSURA = {"genera": "Genera PTOF", "pubblica": "Pubblica"}


def nomi(piano):
    """Every entry's name, made unique in plan order (a page filled twice: #2)."""
    out, seen = [], Counter()
    for e in piano["pagine"]:
        n = nome(e)
        seen[n] += 1
        out.append(n if seen[n] == 1 else f"{n} #{seen[n]}")
    return out


def carica(path):
    p = Path(path)
    return json.loads(p.read_text()) if p.exists() else {"voci": {}}


def prossima(piano, corsa):
    for n, e in zip(nomi(piano), piano["pagine"]):
        st = corsa["voci"].get(n, {}).get("stato")
        if st == "deriva":
            return {"ferma": n, "perche": "the drift gate failed on this page: stop, the maintainer re-maps it"}
        if st != "verificata":
            if e.get("chiusura") == "pubblica":   # last in the plan; still, never with anything left before it
                resto = [m for m, f in zip(nomi(piano), piano["pagine"]) if m != n
                         and corsa["voci"].get(m, {}).get("stato") != "verificata"]
                if resto:
                    return {"ferma": n, "perche": f"{len(resto)} entries not verificata: Pubblica waits ({resto[0]})"}
            return dict(e, nome=n, stato=st)
    return None


def cmd_prossima(argv):
    piano, corsa = json.loads(Path(argv[0]).read_text()), carica(argv[1])
    e = prossima(piano, corsa)
    print(json.dumps(e, ensure_ascii=False) if e else "fatto")


def cmd_segna(argv):
    if len(argv) < 3 or argv[2] not in STATI:
        sys.exit(f"usage: corsa.py segna CORSA NOME {{{'|'.join(STATI)}}} [NOTA]")
    corsa = carica(argv[0])
    v = corsa["voci"].setdefault(argv[1], {"tentativi": 0})
    v.update(stato=argv[2], quando=time.strftime("%Y-%m-%d %H:%M"), nota=" ".join(argv[3:])[:500])
    if argv[2] == "errore":
        v["tentativi"] = v.get("tentativi", 0) + 1
    Path(argv[0]).write_text(json.dumps(corsa, ensure_ascii=False, indent=1) + "\n")
    print(argv[1], "→", argv[2])


def tabellone(piano, corsa):
    rows = Counter()
    for n, e in zip(nomi(piano), piano["pagine"]):
        area = e["chiave"].split("/")[0]
        rows[(area, corsa["voci"].get(n, {}).get("stato") or "da fare")] += 1
    return rows


def cmd_stato(argv):
    piano, corsa = json.loads(Path(argv[0]).read_text()), carica(argv[1])
    rows = tabellone(piano, corsa)
    aree = sorted({a for a, _ in rows})
    cols = ("verificata", "salvata", "errore", "deriva", "da fare")
    print(f"{'area':28}" + "".join(f"{c:>12}" for c in cols))
    for a in aree:
        print(f"{a:28}" + "".join(f"{rows[(a, c)]:>12}" for c in cols))
    tot = len(piano["pagine"])
    fatte = sum(v for (a, c), v in rows.items() if c == "verificata")
    print(f"\n{fatte} of {tot} entries done")
    for n, v in corsa["voci"].items():
        if v.get("stato") in ("errore", "deriva"):
            print(f"  {v['stato']}: {n}: {v.get('nota', '')}")


# What a note for the maintainer never carries, whatever the output it quotes read on a page: an address, a
# phone, a codice fiscale, an IBAN, a line about a password. The note is theirs to send, by email or
# WhatsApp; the maintainer has the plan and the map, so it needs only where the run stopped and why.
TOGLI = [(re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+"), "[email]"),
         (re.compile(r"\b[A-Z]{6}\d{2}[A-EHLMPR-T]\d{2}[A-Z]\d{3}[A-Z]\b", re.I), "[codice fiscale]"),
         (re.compile(r"\bIT\d{2}[A-Z]\d{10}[0-9A-Z]{12}\b", re.I), "[iban]"),
         (re.compile(r"(?<![\w/.-])(\+39[ .]?)?(3\d{2}|0\d{1,3})[ .]?\d{3,4}[ .]?\d{3,4}(?![\w/.-])"), "[telefono]")]
SEGRETO = re.compile(r"password|passw|pwd|credenzial|\bpin\b|otp|token", re.I)
RIGHE_MAX, CARATTERI_MAX = 40, 4000


def pulisci(testo):
    """A text with no address, phone, codice fiscale or IBAN, and no line that speaks of a secret."""
    righe = [r for r in testo.splitlines() if not SEGRETO.search(r)]
    out = "\n".join(righe)
    for pat, al_posto in TOGLI:
        out = pat.sub(al_posto, out)
    return out


def versione():
    """The plugin's version, from the plugin.json above this script (the build) or in plugin/ (the repo)."""
    qui = Path(__file__).resolve()
    for d in qui.parents:
        for p in (d / ".claude-plugin" / "plugin.json", d / "plugin" / "ptof" / ".claude-plugin" / "plugin.json"):
            if p.is_file():
                return json.loads(p.read_text()).get("version", "?")
    return "?"


def nota(piano, corsa, cosa, fase=None, output="", quando=None):
    """The note's text: where the run stands and what stopped it, scrubbed (`pulisci`)."""
    quando = quando or time.strftime("%Y-%m-%d %H:%M")
    rows = tabellone(piano, corsa)
    fatte = sum(v for (_, c), v in rows.items() if c == "verificata")
    dopo = prossima(piano, corsa)
    righe = [f"# PTOF: nota per la persona che ti assiste, {quando}", "",
             f"- Plugin: {versione()}" + (f"; fase {fase}" if fase else ""),
             f"- Corsa: {fatte} di {len(piano['pagine'])} voci verificate; prossima: "
             + ((dopo.get("nome") or dopo.get("ferma") or "?") if dopo else "nessuna (fatto)"), "",
             "## Cosa è successo", "", pulisci(cosa).strip() or "(non detto)", ""]
    ferme = [(n, v) for n, v in corsa["voci"].items() if v.get("stato") in ("errore", "deriva")]
    if ferme:
        righe += ["## Voci ferme", ""] + [f"- {v['stato']}: {n}: {pulisci(v.get('nota', ''))}" for n, v in ferme] + [""]
    out = pulisci(output).strip()
    if out:
        coda = "\n".join(out.splitlines()[-RIGHE_MAX:])[-CARATTERI_MAX:]
        righe += ["## Ultime righe", "", "```", coda, "```", ""]
    righe += ["Niente password né credenziali: questa nota non le contiene."]
    return "\n".join(righe) + "\n"


def cmd_nota(argv):
    fase = None
    if "--fase" in argv:
        i = argv.index("--fase")
        fase, argv = argv[i + 1], argv[:i] + argv[i + 2:]
    if len(argv) < 3:
        sys.exit("nota PIANO CORSA \"COSA\" [--fase N] < OUTPUT")
    piano = json.loads(Path(argv[0]).read_text()) if Path(argv[0]).exists() else {"pagine": []}
    corsa = carica(argv[1])
    output = "" if sys.stdin.isatty() else sys.stdin.read()
    f = Path(f"nota-{time.strftime('%Y-%m-%d-%H%M')}.md")   # the name the skill tells their
    f.write_text(nota(piano, corsa, " ".join(argv[2:]), fase, output))
    print(f.name)


# The wrong-folder guard. With the school built into the plugin, `scuola.py` finds it whatever folder the
# app is working in, so a session opened outside their PTOF project (Cowork doesn't remember the last
# folder) would start the questions over, with their answers sitting in another folder. Their answers and
# the run record are the folder's own: any of these files says the run is here.
FILE_CORSA = ("risposte.json", "piano.json", "corsa.json")


def cartella(qui, scuola_nel_plugin):
    """("ok" | "vuota", why). «vuota» only when the school is built into the plugin and this folder has
    none of the run's files: another folder, or their very first time (the skill asks them which). A school
    found in this folder (`scuola/`, the plugin for every school) or by $PTOF_SCUOLA makes the folder
    the right one; no school at all is phase 0's, never this guard's."""
    qui = Path(qui)
    trovati = [f for f in FILE_CORSA if (qui / f).exists()]
    if trovati:
        return "ok", "la corsa è qui: " + ", ".join(trovati)
    if scuola_nel_plugin is None:
        return "ok", "nessuna scuola: fase 0"
    if not scuola_nel_plugin:
        return "ok", "la scuola non è nel plugin: scuola/ qui, o $PTOF_SCUOLA"
    return "vuota", f"nessuno di {', '.join(FILE_CORSA)} qui"


def scuola_nel_plugin():
    """True: the school was found beside the engine (built into the plugin); False: in the working
    folder or by $PTOF_SCUOLA; None: no school found."""
    import scuola   # here, not at the top: it reads $PTOF_SCUOLA and the folder when imported
    if not scuola.presente():
        return None
    return not os.environ.get("PTOF_SCUOLA") and scuola.RADICE == scuola.MOTORE.parent


def cmd_cartella(argv):
    stato, perche = cartella(Path.cwd(), scuola_nel_plugin())
    print(f"cartella: {stato} ({perche})")


def main(argv):
    cmds = {"prossima": cmd_prossima, "segna": cmd_segna, "stato": cmd_stato, "nota": cmd_nota,
            "cartella": cmd_cartella}
    if not argv or argv[0] not in cmds:
        sys.exit(__doc__)
    cmds[argv[0]](argv[1:])


if __name__ == "__main__":
    main(sys.argv[1:])
