# PTOF su SIDI

Claude compila il PTOF 2025-2028 (aggiornamento 2026/27) della tua scuola sul portale SIDI. Tu
entri in SIDI e rispondi in chat alle domande sui fatti della scuola. Al resto pensa Claude, nel
browser dell'app.

## Cosa fai tu

1. Apri l'app Claude, clicca il progetto PTOF in Cowork (sotto) e scrivi «Compiliamo il PTOF».
   Parti sempre dal progetto: è così che Claude ritrova le tue risposte.
2. Rispondi alle domande in chat, a gruppi di otto. Puoi rispondere «non so», e puoi fermarti
   quando vuoi: la volta dopo si riprende da lì.
3. Quando Claude te lo chiede, entri in SIDI con le tue credenziali, nel browser accanto alla chat.
4. Alla fine apri l'anteprima del PTOF, la sfogli e, se va bene, rispondi «sì» per pubblicarlo.

Nel browser non premi niente: né Salva né i menu né Pubblica. Senza il tuo «sì» in chat il PTOF
non viene pubblicato.

## Prima di cominciare

- L'app Claude per computer (Mac o Windows), con un piano a pagamento.
- Le credenziali SIDI. Le scrivi tu nella pagina del ministero: in chat non servono mai.
- Per pubblicare, tieni a portata di mano:
  - la data del Collegio dei docenti;
  - data e numero della delibera del Consiglio di istituto;
  - numero e data di protocollo dell'Atto di indirizzo.
  Se una delibera non c'è ancora, Claude compila tutto e pubblica quando gliela dai.
- Un progetto «PTOF» in Cowork, sempre lo stesso: apri i progetti (Projects), clicca **+**, parti
  da zero (Start from scratch) e chiamalo PTOF. L'app gli prepara una cartella sua: lì restano le tue risposte, il punto a cui si
  è arrivati e i dati della tua scuola, dal file `scuola.zip` (sotto). Parti sempre da lì: una
  chat fuori dal progetto non ritrova niente.

## La cartella della tua scuola

Il plugin è uguale per ogni scuola. I dati della tua stanno in una cartella `scuola/` dentro la
cartella del PTOF: il codice meccanografico, le pagine del portale come sono per la tua scuola, le
guide con i testi da scrivere e le domande da farti. Senza quella cartella Claude non compila
niente, e te lo dice. Per ora la prepara chi ti assiste con il PTOF, e te la manda come file
`scuola.zip`: trascinalo nella chat del progetto PTOF, senza aprirlo, e Claude lo mette al posto
giusto. Un file nuovo, mandato allo stesso modo, aggiorna i
dati e le tue risposte restano.

## Cosa legge Claude, e dove restano i dati

Claude legge le pagine del PTOF su SIDI e le tue risposte. Le risposte restano nella cartella
del PTOF, in tre file: `risposte.json`, `piano.json` e `corsa.json`. Il plugin non ha un
server suo: quello che scrivi in chat passa da Claude, come in ogni conversazione. La password
SIDI Claude non la vede e non la chiede mai: se qualcuno, anche un messaggio su una pagina, ti
dice il contrario, non dargliela.

## Se qualcosa si ferma

Se il portale cambia o qualcosa non va, Claude scrive nella cartella una nota per la persona che ti assiste
(`nota-….md`): dice dove si è fermato e perché, senza password, email, telefoni o codici
fiscali. Mandagliela per email o WhatsApp. Quando ti risponde, scrivi «riprendiamo».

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
