#!/usr/bin/env python3
"""The SIDI PTOF portal's known defects: impresa-in-un-minuto's defects.yaml and docs/portal-defects.md,
for the PTOF. A defect is something the Ministry's page does wrong (a GET that writes, a Salva that
throws, a required field the page will not let anyone set), not a rule we dislike. This list is the
one record: `difetti.py --write` draws portale/catalogo/difetti.md from it; edit this file, never
the page.

    python3 portale/difetti.py            say whether difetti.md is this list's, and any error
    python3 portale/difetti.py --write    draw difetti.md again

`catalogo.py check` runs errori(): each defect on a page of the catalogue, its evidence still there
(the bench's Salva result in rami.json, the guard's block in sidi.js, or the plan's held item), the
guide or map section that handles it found and holding its word, every `portale` held item of the
plan named by a defect on its page, and difetti.md drawn from this list.

`visto` says where it was seen: «portale» (on the live portal) or «copia» (on the offline copy of the
page, where a request the page makes is cut: a cause the server would remove can't be ruled out).
`breve` is one sentence in Italian; `dove`, `passi` and `atteso` (Italian too) make the report ready to
send: `difetti.py --write` also draws materiale/segnalazione-difetti-sidi.md, one report to the SIDI help
desk, SUE's docs/defect-reports. Nothing is sent from here: sending is the maintainer's or the head teacher's.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import catalogo  # noqa: E402
import scuola  # noqa: E402
import dizionario  # noqa: E402

PAGINA = catalogo.CAT / "difetti.md"
SEGNALAZIONE = scuola.RADICE / "materiale" / "segnalazione-difetti-sidi.md"
# The channel for a report, from the Ministry's note on the 2026/27 update (mappa-sidi.md, Summary)
CANALE = ("numero verde 800 903 080 (assistenza tecnica SIDI); per le questioni amministrative 06 5849 2452 / "
          "06 5849 3206")
PORTALE, COPIA = "portale", "copia"


def D(id, pagina, titolo, cosa, effetto, gestione, prova, visto, quando, breve, dove, passi, atteso):
    """gestione: (guide or map section, a word it must hold). prova: ("erroreJs", text) | ("disabilitato",)
    | ("guardia", text in sidi.js) | ("trattenuto",) | ("apertura", opener, message): the bench's Salva of that
    pop-up or panel (banco.py APERTURE) still says it: what must still hold for the defect to stand.
    dove (the menu path), passi (how to see it), atteso (what should happen): Italian, for the report."""
    return dict(id=id, pagina=pagina, titolo=titolo, cosa=cosa, effetto=effetto, gestione=gestione, prova=prova,
                visto=visto, quando=quando, breve=breve, dove=dove, passi=passi, atteso=atteso)


DIFETTI = [
    D("rav-import-scrive", "scelte-strategiche/02",
      "«Importa priorità e traguardi dal RAV» writes on a GET",
      "The button calls GET /PTOF/ajax/rav/priorita-traguardi/<area>, which replaces the area's "
      "priorità-traguardo pairs with fresh copies from the published RAV: same text, new IDs.",
      "Anything linked to the old pair (a PdM percorso, an ampliamento initiative) could lose the link; "
      "a read that looks safe changes the plan.",
      ("mappa-sidi.md#Incident, 5 December 2026", "same text, new IDs"),
      ("guardia", "ajax/rav/priorita-traguardi"), PORTALE,
      "5 December 2026, by accident while mapping: areas 22 and 24 got new IDs (33 → 38, 34 → 39); no link was lost",
      "Il pulsante «Importa priorità e traguardi dal RAV» modifica i dati con una richiesta GET: "
      "sostituisce le coppie dell'area con copie nuove (stesso testo, nuovi identificativi).",
      "Le scelte strategiche > Priorità desunte dal RAV",
      ["Aprire la pagina con un'area che ha già coppie priorità-traguardo collegate a un percorso del Piano di "
       "miglioramento o a un'iniziativa di ampliamento.",
       "Premere «Importa priorità e traguardi dal RAV».",
       "Le coppie dell'area hanno nuovi identificativi (nel nostro caso 33 → 38 e 34 → 39), senza che sia stato "
       "premuto Salva."],
      "L'importazione dovrebbe chiedere conferma e avvenire con il salvataggio (una richiesta POST), conservando "
      "gli identificativi delle coppie con lo stesso testo e i collegamenti esistenti."),
    D("contesto-salva-errore", "scuola-contesto/02",
      "Analisi del contesto: Salva throws «$summernote is not defined»",
      "The page's Salva handler calls $summernote, which the page never defines (the line that would is "
      "commented out): it throws and sends nothing.",
      "Nothing can be saved on the page; the page has no field of its own (its text comes from the RAV).",
      ("mappa-sidi.md#What the offline bench adds", "$summernote is not defined"),
      ("erroreJs", "$summernote is not defined"), COPIA,
      "5 December 2026, offline bench; the handler is the Ministry's code, the same on the portal",
      "In «Analisi del contesto» il pulsante Salva genera l'errore «$summernote is not defined» e non salva.",
      "La scuola e il suo contesto > Analisi del contesto e dei bisogni del territorio",
      ["Aprire la pagina e premere Salva.",
       "Nella console del browser compare «ReferenceError: $summernote is not defined»; non parte nessun salvataggio."],
      "Salva dovrebbe salvare la pagina, oppure non essere mostrato se la pagina non ha campi propri."),
    D("stem-salva-disabilitato", "curricolo/15",
      "STEM/STEAM list: Salva and Pulisci disabled, with a handler that would throw",
      "Both buttons are shown disabled; their handler calls the same undefined $summernote.",
      "None today: the list page has no field, and each azione is saved in its own form.",
      ("mappa-sidi.md#What the offline bench adds", "Pulisci and Salva are disabled"),
      ("disabilitato",), COPIA,
      "5 December 2026, offline bench",
      "Nella pagina STEM/STEAM i pulsanti Salva e Pulisci sono disattivati e il loro codice "
      "richiama una funzione non definita.",
      "L'offerta formativa > STEM/STEAM",
      ["Aprire la pagina: Salva e Pulisci sono disattivati.",
       "Il loro gestore nel codice della pagina richiama $summernote, che la pagina non definisce."],
      "Pulsanti senza funzione non dovrebbero comparire; se servono, il loro codice dovrebbe funzionare."),
    D("organico-classe-concorso", "modello-organizzativo/02",
      "Organico dell'autonomia: a saved row's pop-up shows no Classe di concorso, and locks it",
      "The summary table shows a Classe di concorso on five of the six saved rows (Docente infanzia, "
      "primaria, sostegno, ADMM). Opening a row, the pop-up disables Ordine scuola and Classe di concorso, "
      "and the Classe menu sits on «-- Seleziona una classe di concorso --» though its options are loaded "
      "(row 1: Docente infanzia, Docente di sostegno). Its Salva then refuses the row: «Il campo Classe di "
      "concorso è obbligatorio».",
      "No row can be changed (not even its description) without deleting and adding it again, which "
      "the plan never does. The six rows are held.",
      ("modello-organizzativo.md#Passo 3", "Classe di concorso"),
      ("apertura", "riga dell'organico", "Il campo Classe di concorso è obbligatorio"), PORTALE,
      "6 December 2026: row 1's pop-up opened on the portal (read only, Salva not pressed): both menus "
      "disabled, the Classe on «-- Seleziona --», its two options loaded, so no server request is missing. "
      "The refusal itself is the bench's: the pop-up's own Salva on the offline copy (banco.py APERTURE)",
      "Nell'organico dell'autonomia la finestra di modifica di una riga salvata non mostra la classe di "
      "concorso (che la tabella riassuntiva riporta) e blocca il menu: il salvataggio è rifiutato («Il campo "
      "Classe di concorso è obbligatorio»).",
      "L'organizzazione > Modello organizzativo > Modalità di utilizzo organico dell'autonomia",
      ["Aprire una riga già salvata dell'organico con la matita (nel nostro caso la prima: Scuola "
       "dell'infanzia, Docente infanzia, 2 unità).",
       "Nella finestra «Classi di concorso» i menu Tipologia scuola e Classe di concorso sono disattivati; la "
       "classe è su «-- Seleziona una classe di concorso --», anche se il menu contiene la voce giusta.",
       "Premendo Salva nella finestra compare «Il campo Classe di concorso è obbligatorio»: la riga non si può "
       "modificare, neanche solo nella descrizione."],
      "La finestra dovrebbe mostrare la classe di concorso salvata (o lasciarla scegliere), così da poter "
      "aggiornare la descrizione e le attività della riga."),
]


def banco():
    """Does the school's folder hold the offline bench (catalogo/rami.json)? The defects' evidence (the
    bench's Salva, the map's sections, difetti.md) lives there: the folder this list was written in.
    A school discovered later has none of it; its plan is still held to the list (below)."""
    return (catalogo.CAT / "rami.json").is_file()


def errori():
    out, visti = [], set()
    pagine = {k for k, _, _ in catalogo.PAGINE}
    import piano
    held = piano.trattenuti()
    if not banco():
        # no bench: only the school's own plan against the list (a held item of the portal's names a defect)
        return [f"difetti: the plan holds «{h['cosa']}» on {h['chiave']} as the portal's, and no defect names it"
                for h in held if h["tipo"] == "portale" and not any(d["pagina"] == h["chiave"] for d in DIFETTI)]
    rami = dizionario.rami_carica()
    sidi = (HERE / "sidi.js").read_text()
    for d in DIFETTI:
        w = f"difetti: {d['id']}"
        if d["id"] in visti:
            out.append(f"{w}: twice")
        visti.add(d["id"])
        if d["pagina"] not in pagine:
            out.append(f"{w}: page {d['pagina']} is not in PAGINE")
        if d["visto"] not in (PORTALE, COPIA):
            out.append(f"{w}: visto {d['visto']!r} is neither {PORTALE} nor {COPIA}")
        fonte, parola = d["gestione"]
        sec = dizionario.section(fonte)
        if sec is None or dizionario.fold(parola) not in dizionario.fold(sec):
            out.append(f"{w}: {fonte} not found or without «{parola}»")
        salva = (rami.get(d["pagina"]) or {}).get("salva") or {}
        kind = d["prova"][0]
        if kind == "erroreJs" and not any(d["prova"][1] in e for e in salva.get("erroreJs", [])):
            out.append(f"{w}: the bench's Salva on {d['pagina']} no longer throws «{d['prova'][1]}» (rami.json): fixed?")
        elif kind == "disabilitato" and not salva.get("disabilitato"):
            out.append(f"{w}: the bench's Salva on {d['pagina']} is no longer disabled (rami.json): fixed?")
        elif kind == "guardia" and d["prova"][1] not in sidi:
            out.append(f"{w}: sidi.js no longer names {d['prova'][1]}: the guard must block it")
        elif kind == "trattenuto" and not any(h["chiave"] == d["pagina"] and h["tipo"] == "portale" for h in held):
            out.append(f"{w}: the plan holds nothing of kind portale on {d['pagina']}")
        elif kind == "apertura":
            ap = next((a for a in dizionario.aperture_di(rami.get(d["pagina"])) if a.get("nome") == d["prova"][1]), None)
            if ap is None:
                out.append(f"{w}: the bench has no opener «{d['prova'][1]}» on {d['pagina']} (banco.py APERTURE)")
            elif not any(d["prova"][2] in m for m in (ap.get("salva") or {}).get("oggi", [])):
                out.append(f"{w}: the bench's Salva of «{d['prova'][1]}» no longer says «{d['prova'][2]}» (rami.json): fixed?")
        elif kind not in ("erroreJs", "disabilitato", "guardia", "trattenuto", "apertura"):
            out.append(f"{w}: unknown evidence {kind!r}")
    for h in held:
        if h["tipo"] == "portale" and not any(d["pagina"] == h["chiave"] for d in DIFETTI):
            out.append(f"difetti: the plan holds «{h['cosa']}» on {h['chiave']} as the portal's, and no defect names it")
    if not PAGINA.exists() or PAGINA.read_text() != pagina():
        out.append("difetti: portale/catalogo/difetti.md is not this list's: python3 portale/difetti.py --write")
    if not SEGNALAZIONE.exists() or SEGNALAZIONE.read_text() != segnalazione():
        out.append("difetti: materiale/segnalazione-difetti-sidi.md is not this list's: python3 portale/difetti.py --write")
    for d in DIFETTI:
        if not (d["dove"] and d["passi"] and d["atteso"]):
            out.append(f"difetti: {d['id']}: the report needs dove, passi and atteso")
    return out


def pagina():
    righe = ["# Portal defects", "",
             "<!-- Drawn from portale/difetti.py by difetti.py --write; edit difetti.py, not this page. -->", "",
             "Things the SIDI PTOF portal does wrong, the PTOF's version of impresa-in-un-minuto's "
             "`docs/portal-defects.md`. Each says where it was seen: on the live portal, or on the offline copy "
             "of the page (where a request the page makes is cut, so a cause on the server can't be ruled out). "
             "`catalogo.py check` holds each one to its evidence and to the section that handles it. "
             "Nothing here has been reported to the Ministry; «In breve» is the sentence for a report.", ""]
    for d in DIFETTI:
        righe += [f"## {d['titolo']}", "",
                  f"- **Page**: `{d['pagina']}`",
                  f"- **What happens**: {d['cosa']}",
                  f"- **Effect**: {d['effetto']}",
                  f"- **How the plan handles it**: {d['gestione'][0]}",
                  f"- **Seen**: {'on the portal' if d['visto'] == PORTALE else 'on the offline copy'}, {d['quando']}",
                  f"- **In breve**: {d['breve']}", ""]
    return "\n".join(righe)


def segnalazione():
    """The report to the SIDI help desk, in Italian, ready to send (never sent from here)."""
    righe = ["# Segnalazione di malfunzionamenti: piattaforma PTOF (SIDI)", "",
             "<!-- Generata da portale/difetti.py (--write) dall'elenco DIFETTI; modificare quello, non questa pagina. -->",
             "", "Pronta da inviare, **non ancora inviata**: inviarla spetta alla scuola.", "",
             f"- **Canale**: {CANALE}.",
             f"- **Scuola**: {scuola.codice() or '(codice meccanografico)'}, PTOF 2025-2028, aggiornamento 2026/27 "
             "(stato «In lavorazione»).",
             f"- **Malfunzionamenti**: {len(DIFETTI)}. Per ognuno: dove si trova, come si vede, cosa ci si aspettava.",
             "", "Gentile assistenza,", "",
             "durante l'aggiornamento 2026/27 del PTOF abbiamo riscontrato i malfunzionamenti che seguono. "
             "Li segnaliamo perché possano essere corretti; restiamo a disposizione per ogni chiarimento.", ""]
    for i, d in enumerate(DIFETTI, 1):
        titolo = d["breve"].split(":")[0].rstrip(".")
        righe += [f"## {i}. {titolo}", "", f"**Dove**: {d['dove']}.", ""]
        if titolo != d["breve"].rstrip("."):
            righe += [f"**In breve**: {d['breve']}", ""]
        righe += ["**Come si vede**:", ""]
        righe += [f"{j}. {x}" for j, x in enumerate(d["passi"], 1)]
        righe += ["", f"**Cosa ci si aspettava**: {d['atteso']}", "",
                  "**Dove l'abbiamo visto**: " + ("sulla piattaforma" if d["visto"] == PORTALE
                                                  else "su una copia della pagina salvata dalla piattaforma "
                                                       "(il codice è quello della piattaforma)") + ".", ""]
    righe += ["Cordiali saluti", ""]
    return "\n".join(righe)


def main(argv):
    if "--write" in argv:
        PAGINA.write_text(pagina())
        SEGNALAZIONE.write_text(segnalazione())
        print(f"wrote {PAGINA.relative_to(HERE.parent)} and {SEGNALAZIONE.relative_to(HERE.parent)}: {len(DIFETTI)} defects")
    err = errori()
    for e in err:
        print(e)
    sys.exit(1 if err else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
