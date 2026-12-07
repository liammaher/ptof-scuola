"""The maintainer's private terms: the list, and how a text is held to it. impresa-in-un-minuto's
plugin/private_terms.py, for the PTOF.

Standard library only: the catalogue's import, the bench, plugin/build.py (every file of the plugin)
and .githooks/pre-push (what a push adds) share this one reading. The list is the maintainer's, outside every
repo (0600), one term per line, # for comments; the PTOF reads impresa's list too, so one list
covers both. Output names a file and a line, never a term: it may end up in a log.
"""
import os
import re
from pathlib import Path

# The variables and the folders the list is looked for under, the PTOF's first, then impresa's
# (newest name first). The first that exists is the list.
ENV = ("PTOF_PRIVATE_TERMS", "IMPRESA_IN_UN_MINUTO_PRIVATE_TERMS", "PORTALI_PRIVATE_TERMS")
FOLDERS = ("ptof", "impresa-in-un-minuto", "portali", "impresa-in-due-minuti", "portale-sue")


def list_path():
    """The list's path; a variable naming a file that isn't there still wins (load() is then empty,
    and the exports refuse: a typo in the variable must not check against nothing)."""
    for name in ENV:
        if os.environ.get(name):
            return Path(os.environ[name])
    config = Path.home() / ".config"
    return next((p for p in (config / f / "private-terms.txt" for f in FOLDERS) if p.is_file()),
                config / FOLDERS[0] / "private-terms.txt")


def load():
    """The terms, one per line (empty when there is no list)."""
    path = list_path()
    if not path.is_file():
        return []
    lines = (l.strip() for l in path.read_text().splitlines())
    return [l for l in lines if l and not l.startswith("#")]


def patterns(terms):
    """A term as a whole word (a number inside a hash doesn't count)."""
    return [re.compile(r"(?<![0-9A-Za-z])" + re.escape(t) + r"(?![0-9A-Za-z])", re.I) for t in terms]


def hits(text, terms, pats=None):
    """The 1-based line numbers of the list whose term is in text: as a whole word, or, for a long
    one, spaced out as a form prints a codice fiscale."""
    pats = pats if pats is not None else patterns(terms)
    flat = re.sub(r"\s+", "", text)
    return [i + 1 for i, p in enumerate(pats) if p.search(text) or (len(terms[i]) >= 9 and p.search(flat))]


def richiedi(chi):
    """The terms, or exit naming where the list was looked for: an export checked against no list
    would still print «no leak»."""
    terms = load()
    if not terms:
        raise SystemExit(f"{chi}: no private-terms list at {list_path()} (or it is empty): nothing to check "
                         f"against; set {ENV[0]} or write the list there")
    return terms
