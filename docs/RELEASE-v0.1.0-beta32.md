# UBUNDROID 0.1.0-beta32

Release preliminare per Ubuntu, da contrassegnare **Pre-release** su GitHub.

## Novità

- Download, invio e copie per aprire o riprodurre un file mostrano l’avanzamento e si possono annullare; le copie interrotte vengono rimosse se non esistevano già.
- Le copie temporanee sul PC vengono eliminate alla chiusura dell’app.
- Errori di anteprima e di lettura cartella nella riga di stato, senza finestra modale; un errore non cancella più le informazioni del telefono.
- Anteprima HEIC/HEIF se è installato `pillow-heif` (facoltativo).
- Rimossi il pannello Wi-Fi manuale (resta la procedura guidata) e il codice non più raggiungibile.
- Il prototipo Android è archiviato nel branch `archive/companion-android`.

## Installazione

Scaricare il file `.deb` e `SHA256SUMS` allegati, poi:

```bash
sha256sum -c SHA256SUMS --ignore-missing
sudo apt install ./ubundroid_0.1.0-beta32_all.deb
```

## Verifica e limiti

147 test desktop automatici. Il lettore GStreamer e la UI sono verificati tramite sostituti simulati;
annullamento e avanzamento anche con un adb simulato. La resa video/audio sul desktop reale,
i trasferimenti annullabili sul telefono e la compatibilità Ubuntu24.04/26.04 devono essere confermati.
Il video viene copiato sul PC prima della riproduzione. I documenti non renderizzabili internamente si aprono con Ubuntu.
