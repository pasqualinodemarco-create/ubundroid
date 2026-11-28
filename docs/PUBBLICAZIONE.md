# Pubblicare una versione

Il pacchetto `.deb` non si versiona nel repository: è un allegato della Release, costruito da GitHub Actions.

1. Aggiornare `VERSION` in `desktop/ubundroid.py` e le note in `docs/RELEASE-v<versione>.md`.
2. Verificare che i test passino (workflow **CI** sul ramo `main`).
3. Creare e pubblicare il tag, per esempio:

   ```bash
   git tag v0.1.0-beta32
   git push origin v0.1.0-beta32
   ```

4. Il workflow costruisce `ubundroid_<versione>_all.deb`, calcola `SHA256SUMS` e crea una **Pre-release**
   usando `docs/RELEASE-v<versione>.md` come descrizione.
5. Controllare la Release su GitHub e, se tutto è corretto, togliere il segno Pre-release solo dopo la verifica su hardware reale.

Non allegare APK finché l’app Android non è stata compilata e verificata (vedi il branch `archive/companion-android`).
