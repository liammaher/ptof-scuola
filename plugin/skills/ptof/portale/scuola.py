#!/usr/bin/env python3
"""Where the school's files are: the one place the engine asks.

The engine (the page scripts, the question and plan engines, the catalogue's readers, the run record)
is the same for every school. What belongs to one school lives in its folder, laid out as the engine
reads it:

    scuola.json                          the school's facts (below)
    portale/dizionario_scuola.json       which guide section fills each box of its pages
    portale/domande/<guide>.py           the pre-flight questions, one module per guide
    portale/piano/<guide>.py             the plan's recipes, one module per guide
    portale/catalogo/pagine/*.json       its pages as crawled (fields, voci, fingerprints)
    portale/catalogo/drift.json          the last crawls
    portale/*.md                         notes the dictionary cites
    materiale/guida-compilazione/*.md    the guides: what to write on each page
    mappa-sidi.md                        the map of its portal

scuola.json: {"codice": the codice meccanografico picked in Scelta contesto, "nome": as said to the
user, "percorsi_nuovi" / "reti_nuove": {name: [question id, answer that creates it]} (piano),
"parole_chiave": [words pdf_check looks for]}.

The folder is, first found: $PTOF_SCUOLA; `scuola/` in the current folder (the user's PTOF folder,
where the skill runs); else the engine's own parent, when it holds a scuola.json (this repository,
or a plugin built with a school inside). A folder named by $PTOF_SCUOLA without scuola.json is an
error, never a silent fallback.

    python3 portale/scuola.py      the school found, or «manca» and where it looked (exit 1)
    python3 portale/scuola.py installa [ZIP]
                                   `scuola.zip` in the current folder (as the maintainer sends it,
                                   `plugin/build.py --motore`) becomes `scuola/`, checked first;
                                   ZIP: a file elsewhere (attached in the chat), checked, then copied
                                   here as scuola.zip and installed
"""
import hashlib
import json
import os
import re
import shutil
import sys
import zipfile
import zlib
from pathlib import Path

MOTORE = Path(__file__).resolve().parent     # the engine's portale/


def _radice():
    env = os.environ.get("PTOF_SCUOLA")
    if env:
        p = Path(env).expanduser().resolve()
        if not (p / "scuola.json").is_file():
            sys.exit(f"PTOF_SCUOLA={env}: no scuola.json there")
        return p
    qui = Path.cwd() / "scuola"
    if (qui / "scuola.json").is_file():
        return qui.resolve()
    return MOTORE.parent


RADICE = _radice()
PORTALE = RADICE / "portale"
GUIDE = RADICE / "materiale" / "guida-compilazione"
CATALOGO = PORTALE / "catalogo"
MAPPA = RADICE / "mappa-sidi.md"
SCHEDA = RADICE / "scuola.json"


def presente():
    return SCHEDA.is_file()


def fatti():
    """scuola.json, or {} when there is no school (the engine alone)."""
    return json.loads(SCHEDA.read_text()) if presente() else {}


def codice():
    return fatti().get("codice", "")


def altra_scuola(dati):
    """The codici a crawl's pages name, when none of them is this school's: another school's crawl
    (the pane dropped this one's download and an older one was taken). [] when it names this school,
    or no codice at all (Scelta contesto's page not in it: nothing to tell by)."""
    nominati = set(re.findall(r"(?<![A-Za-z0-9])[A-Z]{4}\d[A-Z0-9]{5}(?![A-Za-z0-9])", json.dumps(dati, ensure_ascii=False)))
    return [] if not nominati or codice().upper() in nominati else sorted(nominati)


def dove():
    return f"cercata in $PTOF_SCUOLA, {Path.cwd() / 'scuola'}, {MOTORE.parent}"


def richiedi():
    """What can't run without a school (the questions, the plan, the loader) stops here, plainly."""
    if not presente():
        sys.exit(f"manca: nessuna scuola ({dove()})")


def monta(pacchetto, nome):
    """The school's modules of package `nome` (domande, piano) join the engine's: the package's
    __path__ gets the school's folder, so `from domande import Q` in a school module and
    importlib.import_module("domande.<guide>") work as if they sat beside the engine."""
    cartella = str(PORTALE / nome)
    if cartella not in pacchetto.__path__:   # first: a school module never resolves to the engine folder's
        pacchetto.__path__.insert(0, cartella)
    return cartella


# the school's portale/ holds dizionario.py: importable wherever the engine runs from
if str(PORTALE) not in sys.path:
    sys.path.insert(1, str(PORTALE))


# `installa`: the user drops the zip the maintainer sent into their PTOF folder; the skill unzips it,
# so nobody unzips by hand into the wrong place. Only a zip laid out as build.py writes it: every
# name under scuola/, no absolute path, no «..», no link, scuola/scuola.json with a codice.
ZIP = "scuola.zip"
MARCA = ".da-zip"                 # in scuola/: the sha256 of the zip it came from (the same zip twice: nothing)
PRECEDENTE = "scuola-precedente"  # the folder an update replaced, kept once
TETTO = 200 * 1024 * 1024         # bytes once unzipped


# scuola.zip as sent or as a browser renames a second copy: «scuola (1).zip», «scuola-2.zip»; any case
NOME_ZIP = re.compile(r"scuola(\s*\(\d+\)|[ _-]\d+)?\.zip", re.I)


def zip_qui(qui):
    """The zip to install: the newest of those named as NOME_ZIP says (an update saved beside the old
    scuola.zip wins over it); a «scuola-foto.zip» is not one."""
    tutti = sorted((p for p in qui.iterdir() if p.is_file() and NOME_ZIP.fullmatch(p.name)),
                   key=lambda p: (p.stat().st_mtime, p.name))
    return tutti[-1] if tutti else None


def controlla_zip(z):
    """The zip's scuola.json, or raise ValueError saying what is wrong."""
    try:
        zf = zipfile.ZipFile(z)
    except (zipfile.BadZipFile, OSError) as e:
        raise ValueError(f"not a zip ({e})")
    with zf:
        nomi, totale = zf.infolist(), 0
        for i in nomi:
            n = i.filename
            if n.startswith(("/", "\\")) or ":" in n or ".." in Path(n).parts or not n.startswith("scuola/"):
                raise ValueError(f"a name outside scuola/: {n}")
            if (i.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError(f"a link: {n}")
            totale += i.file_size
        if totale > TETTO:
            raise ValueError("too large")
        try:
            rotto = zf.testzip()   # every member read back: a damaged, encrypted or odd zip says so here
            dati = json.loads(zf.read("scuola/scuola.json"))
        except KeyError:
            raise ValueError("no scuola/scuola.json")
        except (RuntimeError, NotImplementedError, zlib.error, zipfile.BadZipFile, OSError, EOFError) as e:
            raise ValueError(f"damaged ({e})")
        except ValueError:
            raise ValueError("scuola/scuola.json is not JSON")
        if rotto:
            raise ValueError(f"damaged ({rotto})")
    if not isinstance(dati, dict) or not dati.get("codice"):
        raise ValueError("scuola/scuola.json has no codice")
    return dati


def installa(qui, da=None):
    """("nessuno" | "già" | "installata" | "ignorato" | "rifiutato", what): `scuola.zip` in `qui` becomes
    `qui/scuola`. An update replaces the folder (the old one kept as scuola-precedente/); the answers and
    the run record sit beside it, never inside, so they stay. A zip that won't do (damaged, laid out
    otherwise, another school's): «ignorato» when a school folder is already here (the run goes on with
    it), else «rifiutato»."""
    qui = Path(qui)
    if da is not None:   # attached in the chat: checked where it is, copied here only if it will do
        da = Path(da)
        if not da.is_file():
            return "rifiutato", f"{da.name}: no such file"
        try:
            controlla_zip(da)
        except ValueError as e:
            return ("ignorato" if (qui / "scuola" / "scuola.json").is_file() else "rifiutato"), f"{da.name}: {e}"
        if da.resolve() != (qui / ZIP).resolve():
            shutil.copyfile(da, qui / ZIP)   # a fresh copy: the newest here, so it is the one installed
    z = zip_qui(qui)
    if not z:
        return "nessuno", "no scuola.zip here"
    sha = hashlib.sha256(z.read_bytes()).hexdigest()
    dest = qui / "scuola"
    marca = dest / MARCA
    if marca.is_file() and marca.read_text().strip() == sha and (dest / "scuola.json").is_file():
        return "già", f"{z.name} already installed"
    ce = (dest / "scuola.json").is_file()
    no = "ignorato" if ce else "rifiutato"
    try:
        dati = controlla_zip(z)
    except ValueError as e:
        return no, f"{z.name}: {e}"
    if ce:
        try:
            prima = json.loads((dest / "scuola.json").read_text())
            prima = str(prima.get("codice", "")) if isinstance(prima, dict) else ""
        except ValueError:
            prima = ""
        if prima and prima.upper() != str(dati["codice"]).upper():
            return no, f"{z.name} is for {dati['codice']}, the folder here for {prima}"
    nuova = qui / ".scuola-nuova"
    shutil.rmtree(nuova, ignore_errors=True)
    try:
        nuova.mkdir()
        with zipfile.ZipFile(z) as zf:
            zf.extractall(nuova)
        (nuova / "scuola" / MARCA).write_text(sha + "\n")
    except (OSError, RuntimeError, NotImplementedError, zlib.error, zipfile.BadZipFile, EOFError) as e:
        shutil.rmtree(nuova, ignore_errors=True)
        return no, f"{z.name}: not unzipped ({e})"
    vecchia = qui / PRECEDENTE
    if dest.exists() or dest.is_symlink():
        if vecchia.is_dir() and not vecchia.is_symlink():
            shutil.rmtree(vecchia)
        elif vecchia.exists() or vecchia.is_symlink():
            vecchia.unlink()
        dest.rename(vecchia)
    (nuova / "scuola").rename(dest)
    shutil.rmtree(nuova, ignore_errors=True)
    return "installata", f"{dati.get('nome', '?')} ({dati['codice']}) from {z.name}"


if __name__ == "__main__":
    if sys.argv[1:2] == ["installa"] and len(sys.argv) <= 3:
        esito, cosa = installa(Path.cwd(), sys.argv[2] if len(sys.argv) == 3 else None)
        print(f"{esito}: {cosa}")
        sys.exit(1 if esito == "rifiutato" else 0)
    if not presente():
        print(f"manca: nessuna scuola ({dove()})")
        sys.exit(1)
    f = fatti()
    print(f"scuola: {f.get('nome', '?')} ({f.get('codice', '?')}), in {RADICE}")
