# PTOF su SIDI

Un plugin per l'app Claude che compila il PTOF 2025-2028 (aggiornamento 2026/27) di una scuola sul
portale SIDI del Ministero. Chi dirige la scuola (o chi lavora al PTOF) entra in SIDI e risponde in
chat alle domande sui fatti della scuola; Claude compila, salva, rilegge e pubblica solo dopo il
suo «sì» in chat.

**La pagina da mandare per installarlo: https://liammaher.github.io/ptof-scuola/**

> Non è un prodotto del Ministero dell'Istruzione e del Merito né è collegato ad esso. Compila: non
> è una consulenza e non decide al posto della scuola. Claude può sbagliare, e il controllo finale
> è di chi dirige la scuola.

## Installazione

Nell'app Claude per computer, senza terminale:

1. Apri **Personalizzazione** (Customize) e la scheda **Plugin**.
2. Clicca **Aggiungi** (Add), poi **Aggiungi marketplace** (Add marketplace) e **Aggiungi da un
   repository** (Add from a repository). Scrivi `liammaher/ptof-scuola` nella casella, scegli la voce
   nell'elenco sotto e clicca **Sincronizza** (Sync).
3. Cerca **PTOF su SIDI** nella casella di ricerca dei plugin e clicca **+** (Add). Se dopo
   **Sincronizza** non compare tra i **Nuovi plugin**, cercalo per nome.
4. Per aggiornarlo: **Aggiungi** → **Gestisci marketplace** (Manage marketplaces) → **⋯** accanto a
   ptof-scuola → **Verifica aggiornamenti** (Check for updates). Un avviso che propone **Concedi
   accesso** a GitHub puoi chiuderlo: non serve.

Se prima avevi caricato un file `ptof.plugin` (**Carica plugin**), rimuovi quel plugin dalla stessa
scheda prima di aggiungere questo: fanno la stessa cosa.

Il plugin si installa solo dal marketplace: non usare **Code › Download ZIP** di GitHub, che scarica
il codice e non il plugin. Il file `scuola.zip` con i dati della scuola è un'altra cosa: lo trascini
nella chat del progetto PTOF. Tra parentesi i nomi dell'app in inglese.

In Claude Code: `/plugin marketplace add liammaher/ptof-scuola`, poi
`/plugin install ptof@ptof-scuola`.

Poi: [plugin/README.md](plugin/README.md) (cosa fai tu, cosa serve, dove restano i dati).

## Cosa c'è qui

    .claude-plugin/marketplace.json   il marketplace: un plugin, `ptof`
    plugin/                           il plugin (114 file): le istruzioni per Claude, i programmi
                                      che lavorano sulla pagina, le domande, il piano
    site/                             la pagina di installazione (GitHub Pages)

## I dati della scuola: la cartella `scuola/`

Il plugin è uguale per ogni scuola. I dati della tua stanno in una cartella `scuola/` dentro la
cartella del PTOF: il codice meccanografico, le pagine del portale come sono per la tua scuola, le
guide con i testi da scrivere e le domande da farti. Senza quella cartella Claude non compila
niente, e te lo dice. Per ora la prepara chi ti assiste con il PTOF, e te la manda come file
`scuola.zip`: trascinalo nella chat del progetto PTOF, senza aprirlo, e Claude lo mette al posto
giusto. Un file nuovo, mandato allo stesso modo, aggiorna i
dati e le tue risposte restano.

Il motore e il suo catalogo del portale, senza dati di nessuna scuola:
[compila-ptof](https://github.com/liammaher/compila-ptof).

## Come nasce

Questo repository è generato: non si modifica a mano. Segnalazioni e domande: nella scheda delle segnalazioni (Issues).

## Licenza

MIT, vedi [LICENSE](LICENSE). Note: [NOTICE.md](NOTICE.md).
