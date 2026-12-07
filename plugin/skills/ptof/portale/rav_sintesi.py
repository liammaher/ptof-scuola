#!/usr/bin/env python3
"""The school's rav.json read from the public RAV: Scuola in Chiaro's «Naviga il RAV», no login.

The page (https://unica.istruzione.gov.it/cercalatuascuola/istituti/<CODICE>/<slug>/valutazione/sintesi/)
embeds the Sistema Nazionale di Valutazione's sintesi, `SINTESI` below with the school's code. Its
«Priorità e traguardi» part gives, per esito area, each priorità with its traguardo and the obiettivi
di processo linked to it (their area and text). It does NOT give the pair's number on the portal (`n`
in rav.json, the hidden numPrtTrg): that comes from the school's crawl of «Priorità desunte dal RAV»
(scelte-strategiche/02), whose `coppie` (crawl.js, since plugin 0.6.3) hold each pair's area code,
number, year and texts. A pair is numbered only when exactly one portal pair has its area and the same
priorità and traguardo (compared word by word, accents and apostrophes folded); never by position.

rav.json as rav.py says: texts as the page shows them, runs of spaces and line breaks made one space;
pairs in the page's order; the obiettivi numbered R1, R2, … by the RAV's area (rav.AREE_PROCESSI's
order), then in the order the page first shows them; an obiettivo's `coppie` in the page's order.
`anno` is the portal pairs' year (the page says none), or --anno.

    python3 portale/rav_sintesi.py leggi [FILE|URL] [--portale RECORD] [--anno AAAA/AA] [--out F [--sovrascrivi]]

With no FILE or URL, the sintesi of scuola.json's code. RECORD is a crawl record of
scelte-strategiche/02 (default: the school's catalogue page). Without --out, prints what it read. The
document goes through rav.errori() and is written only when clean; an existing F is compared field by
field and replaced only with --sovrascrivi. Exit 1 on any pair left unnumbered or any problem.
"""
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rav  # noqa: E402
import scuola  # noqa: E402

SINTESI = "https://snv.pubblica.istruzione.it/snvservizi/sintesi/{codice}"
HOSTS = ("snv.pubblica.istruzione.it", "unica.istruzione.gov.it")   # the only hosts it reads from
FONTE = ("Scuola in Chiaro, «Naviga il RAV» (sintesi pubblica); i numeri delle coppie da «Priorità desunte "
         "dal RAV» del PTOF")
# the portal's esito area codes (the pair's hidden name textAreaPriorita-<code>-<n>; sidi.js AREE_RAV)
CODICI_ESITI = {20 + i: a for i, a in enumerate(rav.AREE_ESITI)}
PAGINA_PORTALE = "scelte-strategiche/02"
SEGNI = {"%": "pct", "+": "piu", "<": "lt", ">": "gt", "=": "eq"}   # piega() keeps them


def spazi(s):
    return " ".join((s or "").split())


def piega(s):
    """For comparing a text, never for writing it: any mark between words (’ ' . ,) a space, accents
    off, lower case («qualita'» and «qualità» are one word); a sign that changes the meaning (% + < >
    =) stays a word of its own."""
    for segno, parola in SEGNI.items():
        s = (s or "").replace(segno, f" {parola} ")
    return rav._piega(re.sub(r"[^\w]+", " ", s or ""))


class _Testi(HTMLParser):
    """The page's h4, h5, span and p texts in order, and where each li starts and each ul ends
    (comments are skipped: the page keeps an old list of obiettivi in one)."""
    TAG = ("h4", "h5", "span", "p")

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.aperti = [], []

    def handle_starttag(self, tag, attrs):
        if tag in self.TAG:
            self.aperti.append([tag, []])
        elif tag == "li":
            self.out.append(("li", ""))
        elif tag == "br":   # a line break is a space: «educazione<br/>socio-emotiva» is two words
            for a in self.aperti:
                a[1].append(" ")

    def handle_endtag(self, tag):
        if tag in self.TAG:
            for i in range(len(self.aperti) - 1, -1, -1):
                if self.aperti[i][0] == tag:
                    t, parti = self.aperti.pop(i)
                    self.out.append((t, spazi("".join(parti))))
                    break
        elif tag in ("ul", "ol"):
            self.out.append(("/ul", ""))

    def handle_data(self, data):
        for a in self.aperti:
            a[1].append(data)


def leggi_pagina(html):
    """(pairs, problems) from the sintesi's HTML: each pair {"area", "priorita", "traguardo",
    "obiettivi": [(area, text), …]} in the page's order. Anything under an esito area laid out
    otherwise than PRIORITA', TRAGUARDO, «Obiettivi di processo collegati» (a list: each item its area,
    then its text) is a problem, never skipped: a pair or an obiettivo is never lost in silence."""
    p = _Testi()
    p.feed(html)
    p.close()
    esiti = {piega(a): a for a in rav.AREE_ESITI}
    coppie, problemi = [], []
    area = stato = None
    aperta = False   # a pair opened under the current esito area
    for tag, t in p.out:
        if tag == "h4":
            area, stato, aperta = (t if piega(t) in esiti else None), None, False
        elif tag == "h5":
            k = piega(t)
            if area is None:
                if k == "priorita":
                    problemi.append(f"a PRIORITA' under no esito area of the RAV (after «{t}»): is the page laid out as before?")
                stato = None
            elif k == "priorita":
                coppie.append({"area": area, "priorita": "", "traguardo": "", "obiettivi": []})
                stato, aperta = "priorita", True
            elif k == "traguardo" and aperta and stato == "priorita":
                stato = "traguardo"
            elif k == "obiettivi di processo collegati" and aperta and stato == "traguardo":
                stato = "obiettivi"
            else:
                problemi.append(f"«{t}» under «{area}» where PRIORITA', TRAGUARDO or «Obiettivi di processo "
                                "collegati» was due: is the page laid out as before?")
                stato = None
        elif area is None or not aperta:
            continue
        elif stato in ("priorita", "traguardo"):
            if tag == "p" and t:
                c = coppie[-1]
                c[stato] = (c[stato] + " " + t).strip()
        elif stato == "obiettivi":
            ob = coppie[-1]["obiettivi"]
            if tag == "/ul":
                stato = None
            elif tag == "li":
                ob.append(["", ""])
            elif tag == "span" and t:
                if not ob or ob[-1][0] or ob[-1][1]:
                    problemi.append(f"pair {len(coppie)}: an area «{t}» not at the start of a list item")
                    ob.append(["", ""])
                ob[-1][0] = t
            elif tag == "p" and t:
                if not ob:
                    problemi.append(f"pair {len(coppie)}: an obiettivo's text outside the list: «{t[:60]}»")
                    ob.append(["", ""])
                ob[-1][1] = (ob[-1][1] + " " + t).strip()
    for i, c in enumerate(coppie, 1):
        for k in ("priorita", "traguardo"):
            if not c[k]:
                problemi.append(f"pair {i} ({c['area']}): no {k} text on the page")
        if not c["obiettivi"]:
            problemi.append(f"pair {i} ({c['area']}): no obiettivi di processo (the RAV links at least one to each priorità)")
        c["obiettivi"] = [tuple(o) for o in c["obiettivi"]]
        for a, t in c["obiettivi"]:
            if not a or not t:
                problemi.append(f"pair {i}: an obiettivo with no " + ("area" if not a else "text") + f" («{(a or t)[:60]}»)")
        for k, v in [("priorita", c["priorita"]), ("traguardo", c["traguardo"])] + [("obiettivo", t) for _, t in c["obiettivi"]]:
            if "\ufffd" in v:
                problemi.append(f"pair {i}: a character the page's encoding lost in a {k} («{v[:60]}»)")
    if not coppie and not problemi:
        problemi.append("no PRIORITA' on the page: is it the «Naviga il RAV» sintesi (snvservizi/sintesi/<code>)?")
    return coppie, problemi


def coppie_portale(rec):
    """The portal's pairs from a crawl record of scelte-strategiche/02: [{"codice": area code, "n",
    "anno": "AAAA/AA" or "", "priorita", "traguardo"}], or None when the record has none read."""
    if not isinstance(rec, dict) or not isinstance(rec.get("coppie"), list):
        return None
    out = []
    for c in rec["coppie"]:
        if not isinstance(c, dict):
            continue
        try:
            cod, n = int(c.get("area")), int(c.get("n"))
        except (TypeError, ValueError):
            continue
        a = str(c.get("anno") or "")
        anno = f"{a[:4]}/{a[4:]}" if re.fullmatch(r"\d{6}", a) else ""
        out.append({"codice": cod, "n": n, "anno": anno, "priorita": spazi(c.get("priorita")),
                    "traguardo": spazi(c.get("traguardo"))})
    return out


def numera(pagina, portale, anno=None):
    """{index of a page pair: n} and the lines saying why the others got none (never a guess). Pairs
    kept word for word across the triennio sit on the portal once a year: of those, the pair of
    `anno` (--anno), else of the newest year, is the RAV's."""
    numeri, perche = {}, []
    if portale is None:
        return numeri, [f"no pair numbers: the school's crawl of {PAGINA_PORTALE} («Priorità desunte dal RAV») "
                        "has no `coppie` (not crawled, or crawled before plugin 0.6.3): crawl it, import, run again"]
    f = piega
    usati = {}
    for i, c in enumerate(pagina):
        # an area code the engine doesn't know is not held against the area (the texts still are)
        stessa_area = [p for p in portale if p["codice"] not in CODICI_ESITI or f(CODICI_ESITI[p["codice"]]) == f(c["area"])]
        uguali = [p for p in stessa_area if f(p["priorita"]) == f(c["priorita"]) and f(p["traguardo"]) == f(c["traguardo"])]
        if len(uguali) > 1 and len({p["anno"] for p in uguali}) == len(uguali):   # one a year: the year's
            uguali = [p for p in uguali if p["anno"] == (anno or max(q["anno"] for q in uguali))]
        breve = f"pair {i + 1} ({c['area']}: «{c['priorita'][:60]}…»)"
        if len(uguali) == 1:
            n = uguali[0]["n"]
            if n in usati:
                perche.append(f"{breve}: the portal's pair {n} has the same texts as pair {usati[n] + 1}: not numbered")
                numeri.pop(usati[n], None)
                continue
            numeri[i], usati[n] = n, i
        elif uguali:
            perche.append(f"{breve}: {len(uguali)} pairs on the portal with these texts "
                          f"({', '.join(str(p['n']) for p in uguali)}): not numbered")
        else:
            simili = [p for p in stessa_area if f(p["priorita"]) == f(c["priorita"]) or f(p["traguardo"]) == f(c["traguardo"])]
            perche.append(f"{breve}: not on the portal" + (
                f"; pair {', '.join(str(p['n']) for p in simili)} there has one of its two texts, the other differs "
                "(the portal holds an older text?)" if simili else ""))
    return numeri, perche


def anno_e_avanzi(numeri, portale, anno=None):
    """(the year, the portal pairs no RAV pair took that are a problem, those only noted). The year is
    --anno, else the one the numbered pairs share (the page says none); a pair of that year left over
    means the page lost one in reading or the portal holds a pair the RAV no longer has: either way
    the maintainer looks before anything is written. Pairs of another year are noted."""
    presi = set(numeri.values())
    if not anno:
        anni = {p["anno"] for p in portale or [] if p["n"] in presi}
        anno = anni.pop() if len(anni) == 1 else ""
    resto = [p for p in portale or [] if p["n"] not in presi]
    stesso = [p for p in resto if not p["anno"] or p["anno"] == anno]
    riga = lambda p: (f"pair {p['n']} on the portal ({CODICI_ESITI.get(p['codice'], p['codice'])}, {p['anno'] or 'no year'}: "  # noqa: E731
                      f"«{p['priorita'][:60]}…») is on no RAV pair read")
    return anno, [riga(p) + ": a pair the page lost, or one the RAV no longer has? Nothing written" for p in stesso], \
        [riga(p) + " (another year: not in rav.json)" for p in resto if p not in stesso]


def documento(pagina, numeri, anno, fonte=FONTE, letto=None):
    """rav.json from the page's pairs and their numbers (only the numbered pairs' obiettivi links)."""
    coppie = [{"n": numeri.get(i), "area": c["area"], "priorita": c["priorita"], "traguardo": c["traguardo"]}
              for i, c in enumerate(pagina)]
    ordine = {piega(a): k for k, a in enumerate(rav.AREE_PROCESSI)}
    visti = {}   # (area, text) folded -> {"area", "testo", "coppie", "primo"}
    for i, c in enumerate(pagina):
        for a, t in c["obiettivi"]:
            k = (piega(a), piega(t))
            o = visti.setdefault(k, {"area": a, "testo": t, "coppie": [], "primo": len(visti)})
            n = numeri.get(i)
            if n is not None and n not in o["coppie"]:
                o["coppie"].append(n)
    obiettivi = sorted(visti.values(), key=lambda o: (ordine.get(piega(o["area"]), len(ordine)), o["primo"]))
    return {"formato": rav.FORMATO, "anno": anno, "fonte": fonte, "letto": letto or date.today().isoformat(),
            "coppie": coppie,
            "obiettivi": [{"sigla": f"R{k}", "area": o["area"], "testo": o["testo"], "coppie": o["coppie"]}
                          for k, o in enumerate(obiettivi, 1)]}


def testo_json(doc):
    """As the hand-written rav.json lays it out: one key a line, an obiettivo's pairs on one line."""
    s = json.dumps(doc, ensure_ascii=False, indent=1)
    return re.sub(r'("coppie": )\[\s+(\d+(?:,\s+\d+)*)\s+\]',
                  lambda m: m.group(1) + "[" + ", ".join(x.strip() for x in m.group(2).split(",")) + "]", s) + "\n"


def differenze(nuovo, vecchio):
    """Field by field, what the read document changes in an existing one (`letto` aside)."""
    out = []
    for k in ("formato", "anno", "fonte"):
        if nuovo.get(k) != vecchio.get(k):
            out.append(f"{k}: {vecchio.get(k)!r} → {nuovo.get(k)!r}")
    vc, nc = rav.coppie(vecchio), rav.coppie(nuovo)
    if list(vc) != list(nc) and set(vc) == set(nc):
        out.append(f"the pairs' order: {list(vc)} → {list(nc)}")
    for n in sorted(set(vc) | set(nc)):
        if n not in nc:
            out.append(f"coppia {n}: only in the existing file")
        elif n not in vc:
            out.append(f"coppia {n}: only in the RAV read")
        else:
            out += [f"coppia {n} {k}: {vc[n].get(k)!r} → {nc[n].get(k)!r}" for k in ("area", "priorita", "traguardo")
                    if vc[n].get(k) != nc[n].get(k)]
    vo = {o.get("sigla"): o for o in vecchio.get("obiettivi") or [] if isinstance(o, dict)}
    no = {o["sigla"]: o for o in nuovo.get("obiettivi") or []}
    for s in sorted(set(vo) | set(no), key=lambda x: (len(str(x)), str(x))):
        if s not in no:
            out.append(f"obiettivo {s}: only in the existing file")
        elif s not in vo:
            out.append(f"obiettivo {s}: only in the RAV read")
        else:
            out += [f"obiettivo {s} {k}: {vo[s].get(k)!r} → {no[s].get(k)!r}" for k in ("area", "testo", "coppie")
                    if vo[s].get(k) != no[s].get(k)]
    return out


def _sicuro(url):
    u = urllib.parse.urlparse(url)
    if u.scheme != "https" or u.hostname not in HOSTS:
        sys.exit(f"refused: {url} is not a page of {' or '.join(HOSTS)} (https)")


class _Rinvii(urllib.request.HTTPRedirectHandler):
    """A redirect is followed only to the RAV's own hosts, over https."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _sicuro(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def scarica(url):
    """The page's HTML by a plain GET (public, no login), only from the RAV's own hosts (redirects
    too); Scuola in Chiaro's page is followed to the sintesi it embeds."""
    _sicuro(url)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; ptof-rav-reader)"})
    try:
        with urllib.request.build_opener(_Rinvii).open(req, timeout=60) as r:
            _sicuro(r.geturl())
            dati, cs = r.read(), r.headers.get_content_charset()
    except (urllib.error.URLError, OSError) as e:
        sys.exit(f"{url}: not read ({e}). Without network from here: the stesura skill says how to save the page")
    if not cs:
        m = re.search(rb'<meta[^>]+charset=["\']?([\w-]+)', dati[:4096], re.I)
        cs = m.group(1).decode() if m else "utf-8"
    try:
        html = dati.decode(cs, errors="replace")
    except LookupError:
        html = dati.decode("utf-8", errors="replace")
    if urllib.parse.urlparse(url).hostname == "unica.istruzione.gov.it":
        m = re.search(r'<iframe[^>]+src="(https://snv\.pubblica\.istruzione\.it/snvservizi/sintesi/[A-Za-z0-9]+)"', html)
        if not m:
            sys.exit(f"{url}: no sintesi embedded (is it the «Naviga il RAV» page?)")
        return scarica(m.group(1))
    return html, url


def _record_portale(path):
    p = Path(path) if path else scuola.CATALOGO / "pagine" / (PAGINA_PORTALE.replace("/", "_") + ".json")
    if not p.is_file():
        return None, f"{p}: no such crawl record"
    try:
        return json.loads(p.read_text()), None
    except (ValueError, UnicodeDecodeError) as e:
        return None, f"{p}: not JSON ({e})"


def cmd_leggi(argv):
    opt = {}
    pos = []
    it = iter(argv)
    for a in it:
        if a in ("--portale", "--anno", "--out"):
            opt[a] = next(it, None)
            if opt[a] is None:
                sys.exit(f"{a} wants a value")
        elif a == "--sovrascrivi":
            opt[a] = True
        else:
            pos.append(a)
    if len(pos) > 1:
        sys.exit(__doc__)
    if pos and not re.match(r"https?://", pos[0]):
        src = Path(pos[0])
        if not src.is_file():
            sys.exit(f"manca: {src}")
        html, fonte_url = src.read_text(encoding="utf-8", errors="replace"), str(src)
    else:
        if not pos and not scuola.codice():
            sys.exit(f"manca: no FILE or URL, and no school's code (scuola.json: {scuola.dove()})")
        html, fonte_url = scarica(pos[0] if pos else SINTESI.format(codice=scuola.codice()))
    pagina, problemi = leggi_pagina(html)
    rec, perche_rec = _record_portale(opt.get("--portale"))
    portale = coppie_portale(rec)
    numeri, perche = numera(pagina, portale, opt.get("--anno"))
    if perche_rec and portale is None:
        perche.insert(0, perche_rec)
    if opt.get("--anno") and not re.fullmatch(r"\d{4}/\d{2}", opt["--anno"]):
        problemi.append(f"--anno {opt['--anno']}: as 2026/27")
    anno, avanzi, note = anno_e_avanzi(numeri, portale, opt.get("--anno"))
    perche += note
    problemi += avanzi
    if not anno:
        problemi.append("no anno: the page gives none and the numbered pairs on the portal give "
                        + ("none" if not numeri else "more than one") + ": --anno AAAA/AA")
    doc = documento(pagina, numeri, anno)
    print(f"read {fonte_url}: {len(pagina)} pairs, {len(doc['obiettivi'])} obiettivi di processo; "
          f"{len(numeri)} of {len(pagina)} pairs numbered from the portal")
    for i, c in enumerate(pagina):
        print(f"  {numeri.get(i, '?'):>3}  {c['area']}: {c['priorita'][:70]}")
    for line in perche:
        print("  " + line)
    if len(numeri) < len(pagina):
        problemi.append(f"{len(pagina) - len(numeri)} pair(s) not numbered (above): nothing written")
    else:
        problemi += rav.errori(doc)
    for line in problemi:
        print(line)
    if problemi:
        sys.exit(1)
    out = opt.get("--out")
    if not out:
        print(testo_json(doc), end="")
        return
    out = Path(out)
    if out.exists() and not out.is_file():
        sys.exit(f"--out {out}: not a file")
    if out.is_file():
        vecchio = rav.carica(out)
        diff = [f"the existing file: {e}" for e in rav.errori(vecchio)]
        diff += differenze(doc, vecchio if isinstance(vecchio, dict) else {})
        if not diff:
            print(f"{out}: the same (only «letto» would change); left as it is")
            return
        print(f"{out}: {len(diff)} difference(s) from the RAV read:")
        for line in diff:
            print("  " + line)
        if not opt.get("--sovrascrivi"):
            print("not written: check each one, then --sovrascrivi")
            sys.exit(1)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(testo_json(doc))
    print(f"written {out}: 0 problems (python3 portale/rav.py {out})")


def main(argv):
    if argv[:1] == ["leggi"]:
        return cmd_leggi(argv[1:])
    sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
