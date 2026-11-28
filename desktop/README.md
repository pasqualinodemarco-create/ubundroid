# UBUNDROID — 1.0.0

Interfaccia italiana per collegare uno smartphone Android al desktop Ubuntu.
Compatibilità progettata per Ubuntu 24.04 e 26.04; pacchetto indipendente
 dall'architettura. Non ancora collaudato sulle due distribuzioni o con hardware reale.

## Installazione

Apri il terminale nella cartella contenente il pacchetto:

```sh
sudo apt update
sudo apt install ./ubundroid_1.0.0_all.deb
ubundroid
```

ADB e Blueman sono dipendenze installate da APT. Se una dipendenza non viene
 trovata, verifica che il repository Universe sia abilitato nelle sorgenti Ubuntu.
Il programma appare anche nel menu delle applicazioni. Non avviarlo con sudo.
Per disinstallarlo: `sudo apt remove ubundroid`.

## Funzioni e preparazione

- **USB:** abilita Debug USB nelle Opzioni sviluppatore, collega un cavo dati,
  sblocca il telefono e autorizza il PC. Aggiorna e seleziona il dispositivo.
- **Wi-Fi, Android 11+:** stessa rete, Debug wireless. La procedura guidata
  (scheda Wi-Fi) cerca il telefono in rete; se non lo trova puoi inserire a mano
  IP e porta di associazione con il codice a sei cifre, poi IP e porta di
  connessione, generalmente diversi. Nessuna apertura automatica della porta
  ADB non autenticata per telefoni vecchi.
- **Informazioni:** modello, produttore, versione Android e stato batteria.
- **File USB/Wi-Fi:** la scheda File mostra la memoria condivisa (`/sdcard/`).
  *Invia al telefono* e *Scarica sul PC* copiano file e cartelle con avanzamento
  e pulsante *Annulla*; una copia interrotta viene rimossa se non esisteva già.
  Creazione cartelle, rinomina, spostamento e cancellazione definitiva con conferma.
  Anteprima, galleria e riproduzione audio/video integrata; le copie temporanee
  sul PC (`~/.cache/ubundroid/opened`) vengono eliminate alla chiusura.
  L'anteprima di HEIC/HEIF è facoltativa: serve il modulo Python `pillow-heif`.
- **Schermo:** il pulsante apre scrcpy in una finestra esterna, con controllo
  mouse e tastiera. Serve installare scrcpy separatamente e averlo nel PATH.
  Guida ufficiale: https://github.com/Genymobile/scrcpy/blob/master/doc/linux.md
  La versione nei repository Ubuntu 24.04 è datata e può non funzionare con
  Android recenti. Nessun binario scrcpy è incluso o scaricato automaticamente.
- **Bluetooth:** pulsanti per associazione, invio e configurazione ricezione,
  che aprono le finestre Blueman. Associa e conferma il codice su PC e telefono.
  Invia scegliendo il destinatario in Blueman. Per ricevere configura Trasferimento
  nei Servizi Bluetooth, condividi dal telefono e accetta sul PC.
  Richiede un adattatore Bluetooth funzionante e supporto OBEX sul telefono.
  Non fornisce controllo schermo, ADB o esplorazione della memoria via Bluetooth.

Le operazioni girano fuori dal thread grafico. Durante un trasferimento
termina o annulla l'operazione prima di avviarne un'altra.
Non chiudere l'app durante una copia. Limite trasferimenti: un'ora.
Notifiche, SMS, chiamate e sincronizzazione automatica non sono inclusi.

## Sorgenti e verifica

```sh
python3 -m unittest discover -s tests -v
./build.sh
```

Controlli effettuati: sintassi Python, test di parsing e validazione, isolamento
argomenti processo, costruzione ed estrazione del pacchetto. Il test reale di
interfaccia, pairing, trasferimento e scrcpy su Ubuntu 24.04/26.04 resta da fare.

Riferimenti:
https://developer.android.com/tools/adb
https://github.com/Genymobile/scrcpy
https://github.com/blueman-project/blueman

Licenza MIT per questo progetto; ADB, Blueman e scrcpy mantengono le loro licenze.

## Novità 1.0.0 (prima versione stabile)

- Download, invio e copie per aprire o riprodurre un file mostrano l'avanzamento
  e si possono annullare; le copie interrotte vengono rimosse se non esistevano già.
- Le copie temporanee sul PC sono eliminate alla chiusura (e quelle vecchie di
  oltre un giorno all'avvio).
- Gli errori di anteprima e lettura cartella restano nella riga di stato, senza
  finestra modale; un errore non sovrascrive più le informazioni del telefono.
- Anteprima HEIC/HEIF se è installato `pillow-heif` (facoltativo).
- Rimossi il pannello Wi-Fi «Configurazione manuale» (la procedura guidata ha
  già l'inserimento manuale) e codice non più raggiungibile.
- `build.sh` legge la versione da `ubundroid.py`.

## Correzioni beta 4

Area stato e risultati sempre riservata prima delle schede espandibili.
Indicatore animato durante le operazioni; pulsante Informazioni disabilitato
durante la lettura; risultati anche nella scheda Dispositivo. Timeout di 10
secondi per ciascuna delle quattro richieste di informazioni (circa 40 secondi
massimi complessivi). Errori mostrati anche nel pannello.

## Rinomina beta 4

Nome ufficiale UBUNDROID; comando `ubundroid`. Installando il pacchetto con APT,
la precedente versione UDROID viene sostituita. Chiudi la vecchia finestra prima
di aggiornare. Mantiene le correzioni di attesa e visualizzazione della beta 3.

## Beta 5

Informazioni divise in Riepilogo e Dettagli tecnici con scorrimento verticale.
Riepilogo di modello, produttore, Android, percentuale batteria e alimentazione
USB; barra del livello batteria. Dati mancanti indicati come Non disponibile.
La lettura delle informazioni della beta 4 è stata confermata dall’utente su
Moto G84 con Android 15; nuovo riepilogo ancora da verificare sul PC reale.

## Beta 6 e regola grafica

Il nome UBUNDROID nell’intestazione deve essere sempre seguito dal numero
di versione in caratteri piccoli. Il valore proviene da VERSION, come il
titolo della finestra, per mantenerli allineati nelle versioni future.

## Beta 7 — File del telefono

Sfoglia cartelle e file del telefono: apri una cartella con doppio clic,
Usa cartella corrente per invio oppure Scegli elemento per ricevere un file
o una cartella. Scorciatoie Download, Immagini, Fotocamera e Documenti.
Le cartelle devono esistere sul telefono; nessuna cartella viene creata.
I collegamenti simbolici e i nomi con caratteri di nuova riga sono esclusi.
Dopo invio viene verificata la presenza del file e mostrato il percorso;
non è una verifica di integrità del contenuto. Se esiste un file omonimo,
ADB può sovrascriverlo. Nessun aggiornamento forzato della galleria.
Browser e trasferimenti beta7 ancora da collaudare sul telefono reale.

## Beta 8 — Correzione timeout cartelle

Una sola scansione nativa con find invece di test shell per ciascun file.
Timeout di lettura 60 secondi. Elenco inserito in blocchi da 200 elementi
per mantenere reattiva la finestra. Messaggio di errore leggibile, stato di
attesa rimosso dopo errore, pulsante Riprova, percorso aggiornato subito.
Richiede find con -printf, incluso nel Toybox di Android recenti.
Non ancora collaudato su Moto G84; il test locale non misura la velocità
della memoria del telefono.

## Beta 9 — Gestione dal PC

Nel browser seleziona un elemento e usa Scarica sul PC, Rinomina, Sposta in…
o Cancella. Nuova cartella crea nella cartella aperta. Sposta in… apre un
selettore di cartelle sul telefono e conferma origine e destinazione.
Rinomina e spostamento rifiutano destinazioni omonime, senza sovrascriverle.
La cancellazione è definitiva e ricorsiva per le cartelle: il dialogo mostra
il percorso e richiede conferma, con No come scelta predefinita.
La radice /sdcard è protetta. Operazioni limitate alla memoria condivisa;
Android può negare l’accesso ad alcune cartelle. La selezione è singola.
Non viene aggiornato forzatamente l’indice della galleria Android.
Le operazioni sono verificate con test locali, ancora da collaudare sul Moto G84.

## Beta 10 — Selezione multipla e anteprima

Ctrl+clic aggiunge o toglie elementi; Maiusc+clic seleziona un intervallo.
Seleziona tutto seleziona gli elementi elencati. Download, Sposta in… e
Cancella lavorano sulla selezione multipla. Rinomina e Scegli elemento
richiedono una selezione singola. In caso di errori il riepilogo distingue
riusciti e falliti; le operazioni già concluse non vengono annullate.

Per anteprima seleziona una sola immagine e premi Anteprima: JPG, PNG, WebP,
BMP e GIF (primo fotogramma), fino a 40 MB. Il file viene copiato in una
cartella temporanea, eliminata dopo lettura. L'immagine è ridotta a massimo
1600 pixel per lato e orientata secondo EXIF. Slider zoom 25–200%, 100%
adatta al pannello, barre di scorrimento. Trascina il divisore centrale
per regolare il pannello. L'anteprima è di sola lettura, non modifica foto.
APT installa Pillow tramite python3-pil e python3-pil.imagetk.
Nuove funzioni ancora da collaudare sul PC e sul telefono reali.

## Beta 11 — Feedback anteprima

Anteprima automatica dopo selezione singola (400 ms), attende eventuali
operazioni ADB in corso. Zoom e Adatta al pannello riservati in basso e
abilitati solo dopo caricamento; percentuale aggiornata in tempo reale.
Gli errori nei callback grafici sono mostrati, invece di rimanere solo nel
terminale. Restano disponibili il pulsante Anteprima e la selezione multipla.
Questa modifica affronta il mancato feedback osservato nella beta 10;
la causa esatta sul PC dell’utente e il risultato restano da verificare.

## Beta 12 — Finestre Bluetooth indipendenti

Blueman, invio Bluetooth e scrcpy non tengono più occupata UBUNDROID
per tutta la durata della finestra esterna. Il monitoraggio conserva log
ed errori senza interrompere o completare eventuali operazioni ADB.
Il menu superiore è etichettato Telefono USB / Wi-Fi: i dispositivi
Bluetooth si scelgono nelle finestre Blueman, non nell’elenco ADB.
Questa modifica corregge l’attesa nell’app, non gli errori di connessione
Bluetooth segnalati dal sistema. Anteprima beta11 confermata dall’utente.

## Beta 13 — Nuovo aspetto e correzioni

Tema grafico rinnovato: testata con identità UBUNDROID, pulsanti piatti con
azione principale evidenziata, schede chiare, elenco file più leggibile
(cartelle in grassetto, righe più alte), indicatore dei dispositivi pronti,
registro con barra di scorrimento, icona applicazione. Usa il font Ubuntu
se presente. Il numero di versione resta accanto al nome (regola beta 6).
Scorciatoie: F5 aggiorna i dispositivi; nel browser Invio apre la cartella,
Backspace sale di un livello, F5 rilegge, Esc chiude.

Correzioni: `adb pair` termina con codice 0 anche con codice errato; ora
l'esito viene letto dal testo e un fallimento è segnalato. Messaggio chiaro
se la cartella di invio non esiste sul telefono. Eliminato un popup spurio
dopo il caricamento dell'anteprima se la selezione cambiava. Scheda Wi-Fi
riorganizzata per non tagliare i pulsanti. Anteprima più fluida durante lo
zoom. Il test grafico è stato eseguito solo in uno schermo virtuale;
rimane da verificare su Ubuntu reale con il telefono.

## Beta 14 — Firma nella testata

Pasqualino De Marco appare in caratteri piccoli in basso a destra nella
banda viola, sulla riga del sottotitolo. Versione piccola accanto a UBUNDROID.

## Beta 15 — Guida se manca scrcpy

Nota vicino al controllo schermo quando scrcpy non è nel PATH. Il pulsante
apre una guida con Copia comando, Guida ufficiale e Chiudi, anche senza
un telefono selezionato. Ricontrolla la presenza di scrcpy a ogni clic,
così dopo l’installazione non occorre riavviare UBUNDROID.
Non installa software automaticamente. Su Ubuntu 24.04 la versione APT
può essere troppo vecchia: è disponibile la guida ufficiale.
Controllo schermo beta14 confermato dall’utente su Moto G84 Android 15.

## Beta 16 — Stato e disponibilità delle funzioni

Stato USB, Wi-Fi o ADB sotto il selettore: distingue pronto, non autorizzato,
offline e assente. Informazioni, browser, invio, ricezione e schermo sono
abilitati solo per un dispositivo pronto e quando non ci sono operazioni.
La disconnessione Wi-Fi è disponibile solo per un dispositivo Wi-Fi pronto.
Il cambio dispositivo svuota il riepilogo precedente. Durante un’operazione
il selettore resta bloccato per evitare cambi di destinazione.
Installazione scrcpy resta accessibile anche senza telefono.
Lo stato viene aggiornato con Aggiorna/F5 e dopo la connessione Wi-Fi,
non tramite sorveglianza continua. La scheda Bluetooth chiarisce le funzioni
e il selettore separato di Blueman; nessuno stato Bluetooth è inventato.

## Beta 17 — Autorizzazione Android e rilevamento automatico

Avvia il server ADB e ricerca i telefoni all’apertura. Il controllo in
background ogni due secondi rileva consenso, collegamento e scollegamento
senza bloccare l’interfaccia o occupare le operazioni sui file.
Non esegue scansioni durante le operazioni in primo piano.
Con USB unauthorized mostra una guida una volta per sessione di consenso
e un pannello Riprova autorizzazione USB (reconnect mirato al telefono).
Android gestisce il consenso RSA: non viene inviata una notifica personalizzata
prima dell’autorizzazione, né vengono eliminate chiavi o autorizzazioni.
I telefoni già autorizzati non richiedono un nuovo consenso a ogni avvio.
I pulsanti si attivano automaticamente dopo il consenso.

## Beta 18 — Gestore File integrato

La scheda File ospita il gestore nella finestra principale, senza finestra
modale. Si apre automaticamente quando è selezionata e il telefono è pronto.
Barra laterale: Memoria interna, Foto, Immagini, Video, Musica, Documenti,
Download. Navigazione Indietro/Avanti/Su, aggiornamento e selezione multipla.
Anteprima inizialmente nascosta: si apre selezionando una foto ed è
nascondibile; divisori regolabili. Ingrandisci finestra massimizza la finestra
principale. Dimensioni e divisori sono ricordati in ~/.config/ubundroid/window.json
o nel percorso XDG_CONFIG_HOME configurato.
Invia file apre un selettore di cartella di destinazione; Scarica sul PC
chiede la destinazione locale. I pulsanti Usa cartella/Scegli/Annulla restano
solo nei selettori. Cambio dispositivo o disconnessione rimuovono il browser
precedente. Comandi di trasferimento e modifica disposti su due righe.
Ricerca, dimensioni/date e miniature non sono incluse in questa versione.
La verifica grafica sul desktop Ubuntu e i trasferimenti reali restano da fare.


## Beta19 — Filtri del gestore File

Filtri combinabili nella cartella corrente: categoria per estensione (immagini, musica, video, documenti, archivi, APK e altri file), ricerca per nome senza distinzione tra maiuscole e minuscole, estensioni personalizzate, file nascosti e ordine A–Z/Z–A. Le cartelle restano visibili per navigare e si possono nascondere. Il contatore mostra elementi visibili e totali; Seleziona tutto e le operazioni agiscono solo sugli elementi visibili selezionati. Azzera filtri ripristina la vista iniziale. Non effettua una scansione ricorsiva e non determina il tipo dal contenuto del file; le categorie HEIC/RAW non estendono i formati dell'anteprima.


## Beta20 — Date dei file

Intervallo Dal/Al per data di modifica del file, inclusivo, formato GG/MM/AAAA o AAAA-MM-GG. Campi vuoti senza limite. Applica date o Invio per applicare. Colonna Modificato il e ordine Più recenti/Più vecchi. Date e ore convertite nel fuso locale del PC; non sono date EXIF dello scatto. Le cartelle restano navigabili. Lettura delle date nella stessa scansione nativa della cartella; se Android non supporta il formato, si ripiega sull'elenco senza date con avviso, senza fingere di filtrare.


## Beta21 — Barra filtri e calendario

Tutti i filtri su una sola riga con scorrimento orizzontale quando la finestra è stretta. Calendario italiano per Dal/Al, navigazione per mese e anno, Oggi e Senza limite. La scelta applica il filtro; inserimento manuale GG/MM/AAAA con Applica o Invio. Ordine Più recente/Meno recente o Nome A–Z/Z–A. Nessuna nuova dipendenza del pacchetto.


## Beta22 — Disposizione stabile del gestore File

Corretto il ripristino dei pannelli che poteva nascondere cartelle ed elenco lasciando l'anteprima a tutta larghezza. Barra laterale con larghezza leggibile; elenco protetto da una larghezza minima proporzionata alla finestra. Anteprima chiusa all'apertura, automatica selezionando una foto; divisione elenco/anteprima conservata come proporzione e limitata a valori utilizzabili. Comandi compatti e gruppi Trasferimento/File e cartelle, maggiore spazio verticale per l'elenco.


## Beta23 — Correzione apertura File

Corretto l'errore Tk “window isn't packed” introdotto nella beta22: la barra azioni integrata non usa più come riferimento il pannello pulsanti riservato ai dialoghi di scelta della destinazione.


## Beta24 — Anteprima e visualizzatore immagini

Anteprima visibile fin dall'apertura della scheda File, mantenendo i limiti dei divisori per cartelle ed elenco. Cursori zoom, barre di scorrimento e divisori più scuri. Pulsante Apri immagine in finestra attivo dopo il caricamento della foto: visualizzatore separato ridimensionabile con zoom 25–400%, adattamento e barre di scorrimento. Usa una copia dell'anteprima già caricata, senza un altro trasferimento; conserva i limiti di formato e risoluzione dell'anteprima.


## Beta25 — Icona UBUNDROID

Nuovo simbolo originale: smartphone bianco con monogramma U arancione, antenne stilizzate e fondo viola sfumato. SVG e PNG da 16 a 512 pixel installati nel tema hicolor; finestra Tk con la stessa grafica in più risoluzioni. Classe finestra UBUNDROID e StartupWMClass corrispondente per associare l'applicazione al collegamento del menu/dock. build_icon.py permette di rigenerare i PNG con Pillow.


## Beta26 — Icona più visibile

Fondo arancione luminoso, telefono bianco più largo e monogramma U viola più spesso. Margini ridotti e forme semplificate per distinguere il programma nella dock scura anche a piccole dimensioni.


## Beta27 — Configurazione Wi-Fi guidata

Configurazione in tre passaggi: istruzioni sul telefono, ricerca mDNS della porta di associazione e codice, ricerca della porta di connessione e verifica ADB. Selezione automatica del telefono connesso. Riconnetti telefono cerca l'ultimo telefono per identità o indirizzo, senza conservare codici o porte temporanee. Ricerca limitata nel tempo e alternativa manuale nella procedura se mDNS è bloccato/non disponibile. Opzioni avanzate contengono i precedenti comandi manuali. Debug Wi-Fi resta necessario. L'app Android è un passaggio successivo e non è inclusa in questo pacchetto.


## Beta28 — Correzione risultati della procedura Wi-Fi

Il registro delle operazioni gestisce ora anche risultati strutturati (tuple, liste, dizionari), conservandoli intatti per la procedura guidata. Corretto il blocco prima della chiamata al passo successivo causato dalla concatenazione di una tupla con testo.


## Beta29 — Galleria immagini e nuova finestra

Ridisegnato il visualizzatore separato: intestazione UBUNDROID con versione piccola, nome del file, comandi Precedente/Successiva e contatore. La galleria segue l’ordine e i filtri dell’elenco File al momento dell’apertura, nella cartella corrente. Sono incluse le immagini visualizzabili (JPG, PNG, WebP, BMP e GIF statico); HEIC/RAW e altri formati privi di anteprima non vengono inclusi. Il contenuto della galleria rimane quello dell’apertura anche se si cambiano cartella o filtri nella finestra principale.

Foto centrata su sfondo scuro, barra zoom raggruppata, Adatta, 100% anteprima e schermo intero. La percentuale di zoom indica la scala rispetto all’anteprima caricata (massimo 1600 px), non rispetto alla risoluzione originale del telefono. Zoom 10–400%; il file originale sul telefono non viene modificato. Barre di scorrimento per immagini ingrandite e trascinamento con il mouse.

Scorciatoie: frecce sinistra/destra per cambiare foto; rotellina per scorrere verticalmente, Maiusc+rotellina per scorrere orizzontalmente, Ctrl+rotellina o +/− per lo zoom. Home o doppio clic adattano alla finestra. F11 commuta schermo intero; Esc esce dallo schermo intero, poi chiude il visualizzatore.

Caricamento delle singole foto dal telefono in un thread separato con messaggio di attesa e pulsanti disabilitati durante il trasferimento. Nessun download dell’intera cartella: mantiene in memoria al massimo tre anteprime. Dopo un errore la foto può essere saltata usando Successiva/Precedente. Limite di 40 MB per il file di anteprima. Chiudendo la finestra vengono interrotti gli aggiornamenti UI; un trasferimento ADB già avviato termina entro il timeout senza riaprire la finestra.

Verifica: 108 test automatici superati, inclusi ordine filtrato, limiti della galleria, caricamento asincrono, cache, errori, chiusura durante il caricamento, zoom, trascinamento, schermo intero e limiti dei trasferimenti. La GUI è verificata tramite test con widget simulati; il comportamento grafico sul desktop Ubuntu e sul telefono fisico va confermato con il pacchetto.


## Beta30 — Visualizzatore per tutti i file e cancellazione dal telefono

La finestra separata segue tutti i file visibili nell’elenco File, mantenendo ordine e filtri correnti; le cartelle non vengono incluse nella galleria. Per vedere ogni categoria imposta Tipo su Tutti e azzera gli altri filtri. Apri un file con doppio clic, Apri file… nella barra inferiore oppure Apri file in finestra nel pannello anteprima.

Le immagini supportate vengono mostrate internamente; alle estensioni precedenti si aggiungono TIFF, ICO e immagini PPM/PGM/PBM. GIF mostra il primo fotogramma. Video, musica, PDF, documenti, archivi, immagini HEIC/RAW e formati sconosciuti hanno una scheda con nome e tipo e possono essere aperti tramite Apri con Ubuntu. La lettura effettiva dipende dalla disponibilità sul PC di un’applicazione e dei codec per quel formato: UBUNDROID non contiene un motore universale per tutti i file. Il pulsante è disponibile anche quando l’anteprima immagine non riesce.

Apri con Ubuntu copia il file originale via ADB in una cartella privata sotto `~/.cache/ubundroid/opened` (o `$XDG_CACHE_HOME/ubundroid/opened`) e usa xdg-open, dipendenza aggiunta al pacchetto. Il nome e l’estensione vengono conservati. Il file sul telefono non viene modificato e le modifiche nell’app esterna non vengono reinviate automaticamente. Le copie restano sul PC affinché i lettori esterni possano usarle; possono essere eliminate dalla cartella cache quando non servono più. Per un download permanente in una cartella scelta usa Scarica sul PC nella scheda File. Prima del trasferimento viene verificato lo spazio libero; messaggio e barra di avanzamento indicano l’operazione in corso.

Elimina dal telefono… o tasto Canc apre una conferma con percorso completo e avverte che la cancellazione è definitiva, senza cestino. Il comando del visualizzatore rimuove un solo file senza ricorsione; non può eliminare una cartella o la radice /sdcard. Dopo il successo aggiorna l’elenco e passa al file successivo, o al precedente se era l’ultimo. Se la galleria diventa vuota i comandi sono disabilitati. Errori di permesso o disconnessione lasciano invariata la selezione. La conferma non elimina eventuali copie già aperte sul PC. La gestione delle cartelle e la cancellazione multipla restano disponibili nella scheda File.

La finestra usa sempre il dispositivo da cui è stata aperta, anche se cambia la selezione nella finestra principale. Le operazioni di apertura e cancellazione condividono il controllo delle operazioni in corso del programma; la cancellazione completata aggiorna l’elenco anche se nel frattempo è stato chiuso il visualizzatore. Restano accessibili soltanto i file che Android autorizza a leggere nella memoria condivisa.

Verifiche: suite automatica del progetto, con test per tutti i tipi di file, conferma annullata, cancellazione dell’ultimo file, errori e chiusura durante l’operazione, aggiornamento elenco, comandi non ricorsivi, spazio insufficiente e copia locale senza esecuzione tramite shell. La GUI e i lettori esterni vanno confermati sul desktop Ubuntu e sul Moto g84: nell’ambiente di sviluppo non è disponibile una sessione grafica.


## Beta31 — Contenuti sopra, controlli sotto e riproduzione integrata

Tutti i comandi del visualizzatore sono raggruppati nella parte bassa: file precedente/successivo, presentazione/riproduzione, schermo intero, apertura esterna, eliminazione, zoom e chiusura. In alto rimangono intestazione, nome e area del contenuto; nessun comando occupa l’area sopra l’immagine. I documenti non renderizzabili internamente mantengono la scheda nome/tipo e il pulsante Apri con Ubuntu in basso.

Video e musica: premi Riproduci qui. Il programma copia il file originale sul PC con controllo dello spazio libero e lo riproduce nello stesso visualizzatore, senza aprire un lettore esterno. Per file grandi il trasferimento iniziale può richiedere tempo: viene mostrato il messaggio Preparazione riproduzione. Non è uno streaming dal telefono. Le copie risiedono nella stessa cache privata delle aperture esterne e vengono riutilizzate durante la sessione della galleria. Il telefono non viene modificato.

Comandi: Riproduci/Pausa/Riprendi, Stop, posizione nella traccia, tempo trascorso/durata e volume. Barra spaziatrice avvia o mette in pausa il contenuto corrente. F11 gestisce lo schermo intero; Esc esce dallo schermo intero e poi chiude. Il lettore viene arrestato quando si cambia file, si avvia la cancellazione o si chiude la finestra. Dopo un errore di codec rimane disponibile Apri con Ubuntu. I formati riproducibili dipendono dai codec GStreamer installati; il pacchetto include le dipendenze base, good e libav.

Immagini: Avvia presentazione mostra una foto ogni cinque secondi, saltando documenti, audio e video. Dopo l’ultima immagine riparte dalla prima fra quelle visibili e filtrate all’apertura della galleria. Pausa presentazione, navigazione manuale o chiusura arrestano il timer. Un errore di caricamento interrompe la presentazione e mostra il motivo. Rimangono zoom, trascinamento e navigazione manuale.

Backend: GStreamer playbin con ximagesink incorporato nel riquadro Tk tramite GstVideoOverlay. Richiede X11 oppure XWayland (usato da Tk nelle sessioni Wayland); nessuna finestra video esterna viene creata intenzionalmente. Le dipendenze vengono installate da apt insieme al .deb: python3-gi, gir1.2-gstreamer-1.0, gir1.2-gst-plugins-base-1.0, gstreamer1.0-plugins-base, gstreamer1.0-plugins-good, gstreamer1.0-libav e gstreamer1.0-x.

Fonti tecniche: https://gstreamer.freedesktop.org/documentation/video/gstvideooverlay.html e https://gstreamer.freedesktop.org/documentation/playback/playbin.html

Verifica: 131 test automatici superati. Le verifiche del lettore e della GUI usano sostituti simulati: includono collegamento alla finestra nativa, URI locali, avvio/pausa, posizione, volume, fine traccia, errore codec, arresto e chiusura durante il trasferimento. Nell’ambiente di sviluppo mancano GStreamer/PyGObject e una sessione grafica: decodifica, audio, ridimensionamento video e compatibilità effettiva Ubuntu24.04/26.04 devono essere provati sul PC dell’utente.
