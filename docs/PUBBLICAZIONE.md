# Pubblicare UBUNDROID su GitHub

Repository dedicato: https://github.com/pasqualinodemarco-create/ubundroid. Il primo caricamento avviene tramite pull request; il pacchetto desktop è incluso nella cartella packages.

1. Creare o scegliere il repository `ubundroid` nel proprio account. Scegliere esplicitamente se pubblico o privato.
2. Inserire nel repository il contenuto della cartella `repository` di questo archivio, mantenendo `desktop/` e `companion/`.
3. Pubblicare il commit iniziale sul ramo principale.
4. Creare una Release con tag `v0.1.0-beta31`, sul commit contenente questi sorgenti.
5. Usare `docs/RELEASE-v0.1.0-beta31.md` come descrizione e segnare **Pre-release**.
6. Allegare `ubundroid_0.1.0-beta31_all.deb` e `SHA256SUMS`, disponibili nella cartella `release-assets` accanto a `repository`.

Per la prima importazione il pacchetto beta31 è disponibile anche in `packages/`. Per le versioni future preferire allegati alle Release, evitando di accumulare pacchetti nella cronologia Git.
Non caricare APK come pronto all’uso finché il prototipo Android non è stato compilato e verificato.
