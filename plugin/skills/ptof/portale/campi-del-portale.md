# Boxes the portal fills itself

The engine's dictionary defaults (`PREDEFINITI` in [dizionario.py](dizionario.py)): boxes of SIDI's
PTOF app that no school fills, because the Ministry fills them (the RAV, the anagrafe, the PNRR
platform) or the page never lets anyone change them. They are the same for every school, so a school
just discovered starts with them answered (kind `portale`). A school's own entry for the same box
always wins: its guide may say more.

Nothing here is a school's fact. Each section names the page key (portale/catalogo.py, `PAGINE`).

## Priorità desunte dal RAV

`scelte-strategiche/02`: the priorità-traguardo pairs, read-only, copied from the school's published
RAV. Never reimport them («Importa priorità e traguardi dal RAV» writes on a GET: the defect register,
`difetti.py`).

## Dettaglio percorso del Piano di Miglioramento

`scelte-strategiche/04/percorso`: the hidden Tag menus (`codLivTag…`) are not shown on the page, and
each pair's priorità beside its box is read-only text.

## Iniziative PNRR

`scelte-strategiche/07/progetto`: the project's title, avviso, description, funding and dates come from
the PNRR platform and are read-only.

## Insegnamenti e quadri orario

`curricolo/03`: the quadri orario marked «Dato estratto» come from the anagrafe, greyed.

## Obiettivi di educazione civica

`curricolo/04/obiettivo` and `curricolo/04/obiettivo-mm`: the obiettivo's description is the Ministry's
text, greyed.

## Priorità nelle schede

`curricolo/06/ampliamento` and `curricolo/scheda-attivita`: the priorità (and traguardo) beside each
RAV pair's box is read-only text; only the box is ticked.

## Attività PNSD del triennio precedente

`curricolo/07/attivita`: an activity of the 2022-25 plan, read-only (its Salva is disabled).

## Inclusione

`curricolo/09`: «Analisi del contesto» is imported from the RAV; never press Importa.

## Moduli di orientamento

`curricolo/16/modulo`: «Numero ore totali» is the sum of the module's hours, computed by the page.

## Gestisci piano

`home/gestione`: «Motivazione della Revisione» in the panel is a disabled copy of the plan's own.
