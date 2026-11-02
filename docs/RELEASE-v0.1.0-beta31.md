# UBUNDROID 0.1.0-beta31

Release preliminare per Ubuntu, da contrassegnare **Pre-release** su GitHub.

## Novità

- Comandi del visualizzatore raggruppati in basso e contenuti nella parte superiore.
- Riproduzione integrata di audio/video con pausa, posizione, volume e arresto.
- Presentazione automatica immagini ogni cinque secondi.
- Galleria di tutti i file filtrati e cancellazione dal telefono con conferma.
- Dipendenze multimediali GStreamer installate insieme al pacchetto tramite APT.

## Installazione

Scaricare il file `.deb` allegato e installarlo con:

```bash
sudo apt install ./ubundroid_0.1.0-beta31_all.deb
```

## Verifica e limiti

131 test desktop automatici. Il lettore GStreamer e la UI sono verificati tramite sostituti simulati:
la resa video/audio sul desktop reale e la compatibilità Ubuntu24.04/26.04 devono essere confermate.
Il video viene copiato sul PC prima della riproduzione. I documenti non renderizzabili internamente si aprono con Ubuntu.

Il prototipo Android 0.2.0-dev1 è disponibile soltanto come sorgente separato: nessun APK è allegato a questa Release.
