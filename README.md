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

Estrarre tutta la cartella della distribuzione e avviare:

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

Gli strumenti per test e packaging sono:

- pytest 8.3.5;
- pytest-qt 4.4.0;
- PyInstaller 6.12.0.

L’ambiente di riferimento è Windows con Python 3.12.10.
L’esecuzione e la distribuzione su macOS/Linux richiedono verifiche dedicate.

## Installazione su Windows

Aprire il terminale nella cartella principale `Rubrica`,
quella che contiene `main.py`.

### Installare Python 3.12

Se è disponibile Python Install Manager:

```powershell
py install 3.12
py -3.12 --version
```

In alternativa, utilizzare un installer ufficiale autorizzato
o il catalogo software aziendale.

### Creare l’ambiente virtuale

```powershell
py -3.12 -m venv .venv312
```

### Installare le dipendenze

Per utilizzare l’applicazione:

```powershell
.\.venv312\Scripts\python.exe -m pip install -r requirements.txt
```

Per includere test e packaging:

```powershell
.\.venv312\Scripts\python.exe -m pip install -r requirements-dev.txt
```

L’installazione iniziale richiede Internet per scaricare le dipendenze.
L’applicazione funziona poi offline.

L’ambiente virtuale deve essere ricreato sul computer destinatario,
non copiato da un altro computer.

## Avvio da sorgenti

```powershell
.\.venv312\Scripts\python.exe main.py
```

Non è necessario attivare l’ambiente.

Attivazione facoltativa in PowerShell:

```powershell
.\.venv312\Scripts\Activate.ps1
python main.py
```

Nel Prompt dei comandi:

```bat
.venv312\Scripts\activate.bat
python main.py
```

Per disattivare:

```text
deactivate
```

Su macOS/Linux, con Python 3.12 disponibile:

```bash
python3.12 -m venv .venv312
.venv312/bin/python -m pip install -r requirements-dev.txt
.venv312/bin/python main.py
```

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
| Elimina | Canc, soltanto nella tabella |
| Salva editor | Ctrl+S |
| Annulla dialogo | Esc, con protezione delle modifiche |
| Modifica riga | Doppio clic |

Canc nei campi di testo non deve eliminare contatti.

I test automatici delle scorciatoie Canc e Ctrl+S hanno evidenziato
timeout: il loro funzionamento deve essere verificato manualmente
prima di dichiararlo validato.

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

I ruoli e gli stili definiti in `theme.py` per i temi colorati
non usano bianco.
Il pulsante di estensione della toolbar ha un disegno separato:
nella versione attuale può ancora mostrare uno sfondo bianco
con Colorato 2 e Colorato 3.

Gli elementi gestiti dal sistema operativo possono conservare
i colori del sistema.

Il font standard è Cascadia Code se disponibile;
altrimenti viene utilizzato il font iniziale del sistema.

Il selettore mostra anteprime dei font installati ed esclude alcuni
font simbolici, barcode e non scalabili.
Il filtro è indicativo, non esaustivo.

Non vengono scaricati o distribuiti font esterni.
L’elenco può differire su un altro computer.
Se il font salvato manca, viene usato quello standard.

Rotella e touchpad non cambiano i selettori chiusi.

Tema, font, dimensione e geometria sono preferenze comuni
dell’applicazione per il profilo del sistema operativo.
Le rubriche restano separate per account.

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

Non viene creato un archivio o uno storico permanente.

La cartella `eliminazioni` contiene soltanto record temporanei
per riprendere eliminazioni account incomplete.
Dopo una pulizia riuscita il record viene rimosso:
è quindi normale che la cartella sia vuota.

Se la pulizia fallisce dopo la rimozione dell’account,
viene mostrato un avviso e il programma ritenta alla successiva
apertura del login.

Un file utenti danneggiato impedisce il recupero automatico.
Record temporanei non validi vengono conservati per la verifica.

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
Un indice danneggiato richiede un ripristino coerente da backup.

## Backup e ripristino

Operare sempre a programma chiuso.

### Backup

Copiare tutta la directory dati in una destinazione protetta,
includendo:

- `utenti.json`;
- `account/indice_account.json`;
- cartelle account;
- contatti e relativi `indice.json`;
- `preferenze.json`, se si vogliono conservare le impostazioni;
- eventuali record di eliminazione incompleta e file `.bak` residui.

Non basta copiare i soli `.txt`.
Hash e salt delle password sono dati sensibili.

Verificare eventuali eliminazioni incomplete.
Prima di interventi manuali conservare una copia integrale dello stato.

### Ripristino

1. Chiudere Rubrica.
2. Conservare una copia dello stato corrente.
3. Ripristinare utenti, cartelle e indici dallo stesso backup.
4. Ripristinare le preferenze se desiderato.
5. Verificare eventuali operazioni incomplete e file `.bak`.
6. Non ripristinare `rubrica.lock`.
7. Avviare e verificare login e contatti.

Non mescolare file utenti, indici e contatti di backup differenti.
Ricreare lo stesso username genera un nuovo UUID
e non ricollega automaticamente i contatti esistenti.

## Sicurezza e limitazioni

- Il login non cifra i contatti.
- Chi accede direttamente al filesystem può leggere o modificare i dati.
- La separazione tra rubriche è applicativa, non una barriera
  tra persone che condividono lo stesso profilo del sistema operativo.
- Recupero password, cambio password e modifica username
  non sono disponibili nell’interfaccia.
- È consentita una sola istanza scrivente sulla directory dati.
- Il lock non blocca programmi esterni.
- Non usare la directory dati su filesystem di rete.
- Gli appunti possono conservare un telefono dopo il logout.
- Indici, rinominazioni e cancellazioni coinvolgono operazioni separate:
  non costituiscono una transazione atomica unica.
- I ripristini automatici gestiscono errori ordinari,
  ma non garantiscono il recupero da ogni arresto improvviso.
- File `.bak` residui dopo un’interruzione richiedono verifica manuale.
- Rubriche molto grandi o dischi lenti possono rallentare la GUI.
- Il menu toolbar usa il nome interno Qt `qt_toolbar_ext_button`,
  da verificare quando si aggiorna PySide6.

## Test

Dalla cartella principale:

```powershell
.\.venv312\Scripts\python.exe -m compileall -q main.py rubrica tests
.\.venv312\Scripts\python.exe -m pip check
.\.venv312\Scripts\python.exe -m pytest tests
```

I test usano dati fittizi e directory temporanee.
Il test degli appunti ripristina il precedente contenuto testuale.

Il controllo sintattico non sostituisce i test.
Un test saltato non equivale a una verifica riuscita.

Prima della distribuzione verificare manualmente:

- login corretto ed errato;
- creazione, modifica, rinominazione ed eliminazione dei contatti;
- persistenza dopo riavvio;
- separazione tra due account;
- eliminazione di un account fittizio;
- scorciatoie e navigazione con Tab;
- tooltip, cinque temi e dimensioni testo;
- ridimensionamento e scaling dello schermo;
- backup e ripristino;
- eseguibile su un altro computer Windows.

Registrare gli esiti reali: il README non certifica che ogni test
o prova manuale sia stata completata.

## Creazione dell’eseguibile Windows

Chiudere Rubrica e avviare:

```powershell
.\.venv312\Scripts\python.exe -m PyInstaller --clean --noconfirm packaging\Rubrica.spec
```

La cartella `dist\Rubrica` viene ricostruita.
Conservare altrove le build che si vogliono mantenere.

Ricopiare il README dopo ogni build:

```powershell
Copy-Item .\README.md .\dist\Rubrica\README.md
```

Avviare:

```powershell
.\dist\Rubrica\Rubrica.exe
```

La build non modifica i dati in AppData.

Gli eseguibili vanno costruiti e verificati per il sistema operativo
destinatario: non esiste una build universale.

La configurazione non firma digitalmente il programma.
Seguire i canali software autorizzati.

## Consegna e distribuzione

### Applicazione Windows

Consegnare l’intera cartella `dist\Rubrica`, eventualmente compressa
in un file ZIP.

La distribuzione deve includere:

- `Rubrica.exe`;
- la cartella `_internal` completa;
- `README.md`.

Il destinatario deve estrarre tutto lo ZIP prima di avviare l’applicazione.
Non deve installare Python.

Non includere account, contatti, credenziali o backup reali nel pacchetto.

### Sorgenti

Per consegnare il progetto sorgente, mantenere la struttura delle cartelle
e includere:

- `main.py`;
- la cartella `rubrica` con i moduli Python;
- la cartella `tests`;
- `requirements.txt`;
- `requirements-dev.txt`;
- `pyproject.toml`;
- `README.md`;
- la cartella `packaging` con `Rubrica.spec`;
- `note venv.txt`, come promemoria dei comandi Windows.

Non è necessario includere:

- ambienti virtuali come `.venv` o `.venv312`;
- cartelle `__pycache__` e `.pytest_cache`;
- la cartella `build`;
- log e temporanei;
- dati personali dell’applicazione.

L’ambiente virtuale deve essere ricreato dal destinatario.
L’eseguibile può essere consegnato separatamente dai sorgenti.

Condividere codice e pacchetti soltanto attraverso canali
e con destinatari autorizzati.

## Corrispondenza con il PDF

La tabella indica la corrispondenza funzionale e le verifiche pertinenti,
non certifica che tutte le prove siano state completate.

| Requisito | Implementazione | Modulo | Verifica |
|---|---|---|---|
| Persona e dati del contatto | Dataclass immutabile | domain.py | Test dominio |
| Lista delle persone | Lista nel servizio | contacts.py | Test servizi |
| Creazione/modifica/eliminazione | Servizio ed editor | contacts.py, ui/editor.py, ui/window.py | Test e prove GUI |
| Tabella con tre colonne | QTableView e proxy | ui/table.py | Test GUI |
| Editor persona | Dialogo modale | ui/editor.py | Test GUI |
| Errore senza selezione | Messaggio esplicito | ui/window.py | Test GUI |
| Conferma eliminazione | Sì/No | ui/common.py | Test e prova manuale |
| Salva e Annulla | Persistenza e conferma scarto | ui/editor.py | Test GUI |
| Persistenza al riavvio | CSV e indici | contacts.py, storage.py | Test persistenza |
| Extra: file per persona | progressivo_nome_cognome.txt | contacts.py | Test nomi dei file |
| Extra: login | Account e scrypt | auth.py, ui/login.py | Test login |
| Extra: toolbar | Icone e menu | ui/common.py | Test e prova manuale |
| Distribuzione JAR | Sostituita da eseguibile PyInstaller | packaging/Rubrica.spec | Build e prova |
| Prova su altro computer | Pacchetto Windows completo | dist/Rubrica | Prova manuale |
| Database | Escluso intenzionalmente | Nessuno | Revisione progetto |

### Adattamenti concordati

- Python/PySide6 al posto di Java/Swing.
- Packaging Python al posto del JAR.
- Un file per persona.
- Rubriche separate per account.
- Età facoltativa ed email aggiuntiva.
- Personalizzazione grafica e menu Profilo.
- Eliminazione account senza archivio.
- Database escluso.

Se la valutazione si basa sul PDF originale,
le sostituzioni tecnologiche e gli eventuali requisiti esclusi
devono essere accettati dal valutatore.