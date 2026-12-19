# Rubrica

Applicazione desktop offline per gestire contatti telefonici,
realizzata in Python con PySide6.

Ogni account locale dispone di una rubrica separata.
Non vengono utilizzati database e non vengono inviati contatti
o credenziali a servizi esterni.

## Funzionalità

- Registrazione e login di account locali.
- Rubrica personale per ogni account.
- Creazione, modifica ed eliminazione dei contatti.
- Tabella con Nome, Cognome e Telefono.
- Pannello dettagli con tutti i dati del contatto.
- Ricerca in tempo reale e ordinamento.
- Copia del telefono negli appunti.
- Conferme di eliminazione e protezione delle modifiche non salvate.
- Personalizzazione di tema, font e dimensione del testo.
- Menu Profilo con Logout ed Elimina account.
- File individuali con progressivo, nome e cognome.
- Blocco delle istanze contemporanee sulla stessa directory dati.

## Utilizzo dell’eseguibile Windows

Dalla cartella della distribuzione (dist/Rubrica) avviare:

```text
Rubrica.exe
```

Non occorre installare Python.

La cartella `_internal` deve rimanere insieme all’eseguibile.
Non distribuire o spostare soltanto `Rubrica.exe`.

I dati vengono salvati nella directory utente, non nella cartella
dell’eseguibile.

## Requisiti per utilizzare i sorgenti

- Python 3.11 o 3.12.
- PySide6 6.8.3.

L’ambiente di riferimento è Windows con Python 3.12.10.
L’esecuzione e la distribuzione su macOS/Linux richiedono verifiche dedicate.


## Registrazione e login

All’avvio viene mostrata la finestra di login.

Premere **Crea account** per registrare un utente.
La registrazione è disponibile anche quando esistono altri account
e non effettua automaticamente l’accesso.

Dopo la registrazione, il nome utente viene compilato nella finestra
di login e occorre inserire la password per accedere.

### Username

- Da 1 a 64 caratteri.
- Spazi iniziali e finali rimossi.
- Nessun carattere di controllo.
- Maiuscole e minuscole distinte durante il login.
- Account distinti soltanto per maiuscole non consentiti.

L’interfaccia non offre una funzione per modificare lo username
di un account esistente.

### Password

Per creare un account, la password deve contenere:

- da 8 a 99 caratteri;
- almeno una lettera maiuscola;
- almeno un carattere speciale;
- nessun carattere di controllo.

Uno spazio non soddisfa il requisito del carattere speciale.

Le password sono memorizzate mediante scrypt, salt casuale
e parametri espliciti, non in chiaro.
La verifica dell’hash usa un confronto a tempo costante.

L’occhio mostra o nasconde la password e diventa sbarrato
quando il testo è visibile.

La password nascosta usa il font di sistema per i pallini;
quella visibile usa il font selezionato nell’applicazione.

Credenziali errate mostrano **Login errato**, senza aprire la rubrica.
Un file utenti danneggiato blocca login e registrazione.

Annulla, Esc e X nella creazione account chiedono conferma
se sono presenti modifiche non salvate.

## Contatti

### Campi obbligatori

- Nome.
- Cognome.
- Telefono.

### Campi facoltativi

- Indirizzo.
- Età.
- Email.

L’età deve essere vuota oppure un intero tra 0 e 130.
Zero è distinto dall’assenza del valore.

Il telefono resta una stringa e conserva zeri iniziali e prefissi.
Sono ammessi 3–20 cifre ASCII, `+` iniziale, spazi, punti,
trattini e parentesi bilanciate non annidate.

Il placeholder del telefono è:

```text
Esempio: +39 333 123 4567
```

È soltanto un esempio di formato, non un valore salvato automaticamente.
La validazione accetta anche numeri di altri Paesi.
Non viene verificata l’esistenza del numero.

L’email viene verificata sintatticamente.
Non vengono inviati messaggi né verificata l’esistenza della casella.
Non sono necessariamente supportate tutte le forme particolari
ammesse dagli standard email.

Nome e cognome accettano Unicode, accenti, apostrofi e trattini.
Gli spazi iniziali e finali vengono rimossi.

Gli omonimi sono consentiti.
Nome, cognome e telefono equivalenti generano un avviso
di possibile duplicato, con possibilità di confermare.

### Operazioni

- **Nuovo:** apre l’editor con campi vuoti.
- **Modifica:** apre il contatto selezionato.
- **Elimina:** richiede conferma con nome e cognome.
- **Copia telefono:** copia il numero senza modificarlo.
- **Salva:** valida e salva prima di chiudere l’editor.
- **Annulla:** chiude senza salvare, con conferma se necessario.

Modifica ed Elimina senza selezione mostrano un messaggio.

Un errore di scrittura mantiene aperto l’editor con i dati inseriti.
Annulla, Esc e X non modificano il contatto originale.

La tabella contiene soltanto Nome, Cognome e Telefono.
Il dettaglio mostra tutti i campi e `-` per quelli non indicati.

Un clic sullo spazio vuoto della tabella deseleziona il contatto.
L’identità del contatto non dipende dalla posizione della riga visualizzata.

## Ricerca e scorciatoie

La ricerca opera su nome, cognome e telefono:

- senza distinzione di maiuscole;
- con normalizzazione degli accenti;
- con tolleranza ai separatori nelle query telefoniche.

Il filtro non modifica i dati salvati.

| Azione | Scorciatoia prevista |
|---|---|
| Nuovo | Ctrl+N |
| Modifica | Ctrl+E |
| Focus sulla ricerca | Ctrl+F |
| Elimina | Canc |
| Salva editor | Ctrl+S |
| Annulla dialogo | Esc, con protezione delle modifiche |
| Modifica riga | Doppio clic |

Le operazioni restano disponibili attraverso i pulsanti.

## Personalizza

L’icona a tavolozza apre:

- **Tema:** Chiaro, Scuro, Colorato 1, Colorato 2, Colorato 3.
- **Font:** standard oppure una famiglia installata sul computer.
- **Dimensione testo:** 12, 14, 16 o 18 pixel logici Qt.

Le impostazioni vengono applicate immediatamente e salvate.
Chiudi non annulla le modifiche grafiche già applicate.

Il tema predefinito è Scuro.

I tre temi colorati usano disposizioni differenti dei sei colori:

- corallo;
- pesca;
- ocra;
- verde petrolio;
- blu ardesia;
- blu notte.

Il font standard è Cascadia Code se disponibile;
altrimenti viene utilizzato il font iniziale del sistema.

Il selettore mostra anteprime dei font installati ed esclude alcuni
font simbolici, barcode e non scalabili.

Non vengono scaricati o distribuiti font esterni.
L’elenco può differire su un altro computer.


## Profilo

Il pulsante Profilo si trova a destra di Personalizza
nella finestra autenticata.

Contiene:

- **Logout:** chiude la sessione e torna al login.
- **Elimina account:** richiede conferma prima di rimuovere
  l’account e i suoi contatti.

I comandi rimangono accessibili attraverso il menu della toolbar
quando lo spazio della finestra è ridotto.

## Eliminazione account e contatti

L’eliminazione di un contatto rimuove il file e la sua associazione
da `informazioni/indice.json`.

L’eliminazione di un account rimuove:

- l’account da `utenti.json`;
- la cartella personale con i contatti;
- l’associazione da `indice_account.json`.

Gli altri account restano invariati.
Il valore `last_id` viene conservato per non riutilizzare i progressivi.

La cartella `eliminazioni` contiene soltanto record temporanei
per riprendere eliminazioni account incomplete.
Dopo una pulizia riuscita il record viene rimosso:
è quindi normale che la cartella sia vuota.

Se la pulizia fallisce dopo la rimozione dell’account,
viene mostrato un avviso e il programma ritenta alla successiva
apertura del login.

L’eliminazione ordinaria non è una cancellazione sicura del disco.
Backup e strumenti di recupero possono conservare copie.
Le copie di backup non vengono eliminate.

## Directory dati

| Sistema | Directory principale |
|---|---|
| Windows | `%LOCALAPPDATA%\Rubrica` |
| macOS | `~/Library/Application Support/Rubrica` |
| Linux | `$XDG_DATA_HOME/Rubrica` oppure `~/.local/share/Rubrica` |

Su Linux il percorso alternativo viene usato se `XDG_DATA_HOME`
non è un percorso assoluto.

Organizzazione indicativa, con nomi fittizi:

```text
Rubrica/
├── utenti.json
├── preferenze.json
├── rubrica.lock
├── eliminazioni/
└── account/
    ├── indice_account.json
    └── 1_Mario/
        └── informazioni/
            ├── indice.json
            ├── 1_Lucia_Bianchi.txt
            └── 2_Paolo_Rossi.txt
```

Le cartelle account hanno formato `progressivo_username`.
Il progressivo viene associato all’account quando viene preparata
la sua rubrica al login.

Gli username vengono ripuliti soltanto per il nome della cartella.
L’identità tecnica resta l’UUID.

La directory dati non dipende dalla cartella corrente
o dalla directory temporanea di PyInstaller.

Per aprirla su Windows:

```powershell
explorer.exe "$env:LOCALAPPDATA\Rubrica"
```

## Persistenza dei contatti

Ogni contatto usa un file:

```text
progressivo_nome_cognome.txt
```

Il progressivo è separato per rubrica e non viene riutilizzato.
Sono possibili buchi nella numerazione.

Modificando nome o cognome e salvando:

- il nome del file viene aggiornato, se i componenti ripuliti cambiano;
- `indice.json` viene aggiornato quando il file viene rinominato;
- UUID e progressivo restano invariati.

I componenti del nome del file vengono ripuliti e abbreviati,
senza alterare i dati nel contatto.

Il file contiene un record CSV UTF-8 con delimitatore `;`:

```text
nome;cognome;indirizzo;telefono;eta;email
```

Esempio fittizio:

```text
Lucia;Bianchi;Via dei Test;001234567;;lucia@example.com
```

Il quoting CSV gestisce virgolette e punti e virgola.

`indice.json` associa UUID e nomi dei file.
`indice_account.json` associa UUID account e progressivi.
Gli indici sono necessari e non devono essere modificati manualmente.

Le scritture usano temporanei, flush, fsync e sostituzione del file.
La memoria viene aggiornata dopo l’operazione persistente riuscita.

Le modifiche che richiedono rinominazione conservano temporaneamente
l’originale in un file `.rubrica-modifica-*.bak` per il ripristino
in caso di errore.

I file corrotti non vengono cancellati automaticamente.

