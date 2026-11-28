# UBUNDROID

Interfaccia desktop italiana per collegare uno smartphone Android a Ubuntu.
Progetto di **Pasqualino De Marco**.

> Software personale, pubblicato su GitHub così com’è: senza garanzie e senza assistenza.
> Puoi usarlo, studiarlo e adattarlo secondo la licenza MIT.

**Desktop: 0.1.0-beta32.** Compatibilità prevista con Ubuntu 24.04 e 26.04.
Versione beta: le funzioni multimediali devono ancora essere confermate su hardware reale.

## Funzioni desktop

- Collegamento USB e Wi-Fi tramite ADB, con procedura guidata per l’associazione wireless.
- Informazioni del telefono e batteria.
- File manager della memoria condivisa: download, invio, rinomina, spostamento, cartelle e cancellazione con conferma.
- Trasferimenti con avanzamento e pulsante Annulla.
- Selezione multipla, filtri per nome, tipo e data, calendario e ordinamento.
- Visualizzatore con zoom, galleria e presentazione immagini.
- Riproduzione audio/video integrata tramite GStreamer, dopo copia del file sul PC (la copia viene eliminata alla chiusura).
- Apertura dei documenti con le applicazioni associate su Ubuntu.
- Controllo dello schermo tramite scrcpy opzionale.
- Associazione e trasferimenti Bluetooth tramite Blueman.

La gestione completa di file e schermo richiede ADB USB o Wi-Fi. Bluetooth non offre le stesse funzioni.
Il programma accede ai contenuti locali autorizzati da Android, non alla libreria cloud di Google Foto.

## Installazione

Scarica `ubundroid_<versione>_all.deb` e `SHA256SUMS` dalla pagina [Releases](../../releases) e, dalla cartella del file, esegui:

```bash
sha256sum -c SHA256SUMS --ignore-missing
sudo apt install ./ubundroid_0.1.0-beta32_all.deb
ubundroid
```

APT installa le dipendenze. Avvia il programma come utente normale.
Per USB abilita Debug USB sul telefono e autorizza il computer; per Wi-Fi segui la procedura guidata.

## Contenuto del repository

| Cartella | Contenuto |
| --- | --- |
| `desktop/` | Applicazione Ubuntu, icone, test e costruzione del pacchetto `.deb` |
| `docs/` | Note della Release e istruzioni per pubblicarla |
| `.github/workflows/` | Controllo automatico (test e costruzione del pacchetto) |

Il prototipo di app Android per l’associazione senza ADB è stato archiviato nel branch
[`archive/companion-android`](../../tree/archive/companion-android): non è integrato né verificato.

## Compilare il desktop

Su Ubuntu servono Python 3.10+, Tkinter, Pillow e dpkg-deb:

```bash
sudo apt install python3-tk python3-pil python3-pil.imagetk dpkg-dev
cd desktop
python3 -m unittest discover -s tests -q
sh build.sh
```

Il pacchetto viene generato nella radice del repository.
Le dipendenze d’esecuzione complete sono dichiarate in `desktop/build.sh`; la versione si cambia solo in `desktop/ubundroid.py`.
Ulteriori dettagli e cronologia: [documentazione desktop](desktop/README.md).

## Stato delle verifiche

La suite desktop comprende 147 test automatici, eseguiti anche su GitHub Actions.
Molti test UI e multimediali usano componenti simulati: il loro superamento non certifica riproduzione audio/video,
interfaccia grafica o compatibilità hardware sulle due versioni Ubuntu.
Le prove precedenti del progetto sono state svolte con Motorola moto g84 5G, Android15.
Le novità della beta32 (annullamento e avanzamento dei trasferimenti) sono verificate con test e con un adb simulato, non ancora sul telefono.

## Contribuire

Per segnalare un problema indica versione UBUNDROID, versione Ubuntu, collegamento usato e passaggi per riprodurlo.
Prima di allegare log rimuovi codici di associazione e informazioni personali.
Per modifiche al codice esegui i test e descrivi la verifica nella pull request.

## Licenza

[MIT](LICENSE). Le dipendenze esterne mantengono le proprie licenze e vengono installate separatamente.
