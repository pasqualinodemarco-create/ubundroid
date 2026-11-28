# UBUNDROID 1.0.0

Prima versione stabile per Ubuntu 24.04 e 26.04.

## Novità rispetto alla beta31

- Download, invio e copie per aprire o riprodurre un file mostrano l’avanzamento e si possono annullare; le copie interrotte vengono rimosse se non esistevano già.
- Le copie temporanee sul PC vengono eliminate alla chiusura dell’app.
- Errori di anteprima e di lettura cartella nella riga di stato, senza finestra modale; un errore non cancella più le informazioni del telefono.
- Anteprima HEIC/HEIF se è installato `pillow-heif` (facoltativo).
- Rimossi il pannello Wi-Fi manuale (resta la procedura guidata) e il codice non più raggiungibile.
- Il prototipo Android è archiviato nel branch `archive/companion-android`.

## Installazione

```bash
sha256sum -c SHA256SUMS --ignore-missing
sudo apt install ./ubundroid_1.0.0_all.deb
```

## Limiti noti

- 147 test automatici, molti con componenti simulati: non certificano la resa audio/video né la grafica sul desktop reale.
- La riproduzione video usa X11/XWayland (`ximagesink`): da confermare su Ubuntu 26.04. In caso di problemi usare «Apri con Ubuntu».
- Il video viene copiato sul PC prima della riproduzione.
- Rinomina e spostamento usano `mv -T` della shell di Android: da confermare sui telefoni più vecchi.
- Prove su telefono svolte con Motorola moto g84 5G, Android15.
