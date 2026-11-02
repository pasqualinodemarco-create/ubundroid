# UBUNDROID

Interfaccia desktop italiana per collegare uno smartphone Android a Ubuntu.
Progetto di **Pasqualino De Marco**.

**Desktop: 0.1.0-beta31.** Compatibilità prevista con Ubuntu 24.04 e 26.04.
Versione beta: le nuove funzioni multimediali devono ancora essere confermate su hardware reale.

## Funzioni desktop

- Collegamento USB e Wi-Fi tramite ADB, con procedura guidata per l’associazione wireless.
- Informazioni del telefono e batteria.
- File manager della memoria condivisa: download, invio, rinomina, spostamento, cartelle e cancellazione con conferma.
- Selezione multipla, filtri per nome, tipo e data, calendario e ordinamento.
- Visualizzatore con zoom, galleria e presentazione immagini.
- Riproduzione audio/video integrata tramite GStreamer, dopo copia del file sul PC.
- Apertura dei documenti con le applicazioni associate su Ubuntu.
- Controllo dello schermo tramite scrcpy opzionale.
- Associazione e trasferimenti Bluetooth tramite Blueman.

La gestione completa di file e schermo richiede ADB USB o Wi-Fi. Bluetooth non offre le stesse funzioni.
Il programma accede ai contenuti locali autorizzati da Android, non alla libreria cloud di Google Foto.

## Installazione

Scarica [ubundroid_0.1.0-beta31_all.deb](packages/ubundroid_0.1.0-beta31_all.deb) dalla cartella `packages` (apri il file e usa Download raw file).
La prima importazione include il pacchetto nel repository; una futura Release potrà distribuirlo come allegato.
Chiudi un’eventuale istanza precedente e, dalla cartella del pacchetto, esegui:

```bash
sudo apt install ./ubundroid_0.1.0-beta31_all.deb
ubundroid
```

APT installa le dipendenze. Avvia il programma come utente normale.
Per USB abilita Debug USB sul telefono e autorizza il computer; per Wi-Fi segui la procedura guidata.

## Contenuto del repository

| Cartella | Contenuto |
| --- | --- |
| `desktop/` | Applicazione Ubuntu, icone, test e costruzione del pacchetto `.deb` |
| `companion/android/` | Sorgenti del prototipo Android 0.2.0-dev1 |
| `companion/desktop/` | Servizio sperimentale per l’associazione con l’app Android |
| `companion/tests/` | Test HTTPS dell’associazione sperimentale |
| `docs/` | Note della Release e istruzioni per pubblicarla |
| `packages/` | Pacchetto desktop precompilato beta31 e checksum SHA-256 |

## Compilare il desktop

Su Ubuntu servono Python 3.10+, Tkinter, Pillow e dpkg-deb:

```bash
sudo apt install python3-tk python3-pil python3-pil.imagetk dpkg-dev
cd desktop
python3 -m unittest discover -s tests -q
sh build.sh
```

Il pacchetto viene generato nella radice del repository.
Le dipendenze d’esecuzione complete sono dichiarate in `desktop/build.sh`.
Ulteriori dettagli e cronologia: [documentazione desktop](desktop/README.md).

## App Android sperimentale

Il prototipo prepara un’associazione cifrata sulla rete locale senza ADB. Non è integrato nella beta31.
**Non è disponibile un APK compilato e verificato.** I sorgenti Android non sono stati provati sul telefono.
Il prototipo non espone ancora funzioni di gestione file o controllo schermo.

Requisiti di compilazione: Android SDK35, JDK17, Gradle8.11.1 e Android Gradle Plugin8.9.2.
Il Gradle Wrapper non è incluso. Istruzioni: [companion/README.md](companion/README.md).

Per i test del servizio PC, con `python3-cryptography` installato:

```bash
cd companion
python3 -m unittest discover -s tests -q
```

## Stato delle verifiche

La suite desktop comprende 131 test automatici; il servizio companion ha 10 test HTTPS.
Molti test UI e multimediali usano componenti simulati: il loro superamento non certifica riproduzione audio/video,
interfaccia grafica o compatibilità hardware sulle due versioni Ubuntu.
Le prove precedenti del progetto sono state svolte con Motorola moto g84 5G, Android15.

## Contribuire

Per segnalare un problema indica versione UBUNDROID, versione Ubuntu, collegamento usato e passaggi per riprodurlo.
Prima di allegare log rimuovi codici di associazione e informazioni personali.
Per modifiche al codice esegui i test della componente interessata e descrivi la verifica nella pull request.

## Licenza

[MIT](LICENSE). Le dipendenze esterne mantengono le proprie licenze e vengono installate separatamente.
