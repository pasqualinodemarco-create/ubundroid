# UBUNDROID Companion 0.2.0-dev1

Prototipo sorgente dell’associazione tramite app Android, separato da UBUNDROID desktop 0.1.0-beta28. Non contiene un APK compilato. Non sostituisce il pacchetto desktop installato.

## Collegamenti

| Modalità | Stato di questa versione |
| --- | --- |
| App Android su rete locale Wi-Fi | Implementazione sorgente dell’associazione, da compilare e provare sul telefono |
| PC su Ethernet, telefono su Wi-Fi allo stesso router | Previsto dallo stesso protocollo; non serve il Wi-Fi sul PC |
| Internet | Non richiesto per associare o verificare il collegamento; serve per scaricare strumenti di compilazione |
| USB / Wi-Fi tramite ADB | Rimangono nel desktop beta28; nessun cambiamento |
| Bluetooth tramite app | Non implementato; Blueman resta disponibile nel desktop beta28 |
| Hotspot | Possibile se PC e telefono comunicano sulla rete creata dall’hotspot; non verificato |

L’app comunica direttamente con il servizio locale del PC. Non usa ADB e non richiede Opzioni sviluppatore, Debug USB o Debug Wi-Fi. Su reti ospiti con isolamento tra dispositivi potrebbe non collegarsi.

## Cosa è implementato

- Invito monouso valido cinque minuti, generato sul PC: link UBUNDROID e QR facoltativo.
- Conferma esplicita nell’app e sul PC; richiesta PC con attesa massima di trenta secondi.
- TLS con identità del certificato SHA-256 inclusa nell’invito e verificata dal client Android prima di trasmettere credenziali.
- Certificato persistente sul PC; credenziali hash sul PC e cifrate con Android Keystore nell’app.
- Associazione ricordata dopo il riavvio; verifica manuale della connessione senza nuovo invito.
- Aggiornamento manuale dell’IP del PC nell’app senza cambiare identità o associazione.
- Revoca dei telefoni dal PC; rimozione locale dell’associazione nell’app.

## Avvio del prototipo PC

Estrai l’archivio. Su Ubuntu 24.04 o 26.04 installa le dipendenze e avvia:

```bash
sudo apt install python3-tk python3-cryptography python3-qrcode python3-pil.imagetk
cd companion/desktop
python3 pairing.py
```

Controlla l’indirizzo IPv4 locale del PC indicato nella finestra. Se ci sono più schede di rete o una VPN, correggilo con l’indirizzo della rete condivisa con il telefono. Il servizio usa TCP 38473 ed è attivo mentre la finestra rimane aperta. Un firewall configurato deve permettere questa porta dalla rete locale.

Il QR richiede qrcode/Pillow. È possibile usare il link copiato anche senza QR. In questo prototipo l’app non include uno scanner: puoi aprire il link con un lettore QR compatibile con lo schema `ubundroid://` oppure incollare l’invito nell’app. Il lettore della fotocamera di alcuni telefoni può non aprire schemi personalizzati.

Configurazione prototipo: `$XDG_CONFIG_HOME/ubundroid-companion`, oppure `~/.config/ubundroid-companion`. È separata dalla configurazione desktop esistente. Non condividere la chiave privata o gli inviti con altri utenti.

## Compilazione Android

Il progetto è Java nativo, Android 8+ (API26), target Android15 (API35), con icona UBUNDROID. Per la compilazione: JDK17, Android SDK35 e Build Tools35.0.0, Gradle8.11.1, Android Gradle Plugin8.9.2.

Apri la cartella `android` in Android Studio, configura SDK e Gradle, oppure con Gradle8.11.1 disponibile:

```bash
cd companion/android
# ANDROID_HOME deve indicare il tuo SDK; oppure configura sdk.dir in local.properties.
gradle :app:assembleDebug
```

Risultato atteso: `app/build/outputs/apk/debug/app-debug.apk`. Questo archivio non include Gradle Wrapper né Android SDK. Per distribuire una versione ufficiale occorrono compilazione verificata e firma di rilascio.

Documentazione strumenti:
- https://developer.android.com/build/releases/agp-8-9-0-release-notes
- https://developer.android.com/build/building-cmdline
- https://developer.android.com/privacy-and-security/keystore

## Primo test sul Moto g84

1. Compila e installa l’APK di prova sul telefono.
2. Avvia `pairing.py` sul PC, entrambi sulla stessa rete.
3. Premi Crea nuovo invito sul PC.
4. Nell’app incolla l’invito completo e premi Associa al PC.
5. Conferma nell’app e poi sul PC entro trenta secondi.
6. Premi Verifica connessione. Riavvia l’app e il servizio PC e ripeti la verifica: non deve chiedere un nuovo invito.
7. Premi Revoca telefoni sul PC: la verifica nell’app deve essere rifiutata. Crea un nuovo invito per associare nuovamente.

Un invito scaduto, rifiutato o già utilizzato va rigenerato. Dimentica questo PC cancella le credenziali sul telefono; per revocare effettivamente l’accesso usa anche Revoca telefoni sul PC.

## Verifica effettuata e limiti

Dieci test automatici del servizio PC con traffico HTTPS reale in locale: associazione, conferma/rifiuto, persistenza, autorizzazione, revoca, scadenza, riutilizzo vietato, sostituzione invito, impronta certificato errata, input non valido e errore di salvataggio.

Non sono state compilate o eseguite le sorgenti Android: SDK e Gradle non sono disponibili nell’ambiente di preparazione. Non è stata verificata la GUI Tkinter su un desktop grafico né la comunicazione tra Ubuntu e Moto g84. Compatibilità Ubuntu24.04/26.04 prevista, da verificare sulle due versioni.

Il servizio è un prototipo di associazione, non un servizio di produzione né un componente integrato nella beta28. Nessuna API di gestione file o controllo schermo è esposta. La verifica della connessione è manuale; non c’è ricerca automatica del PC, servizio Android in background, scanner QR integrato o riconnessione automatica.

## Passi successivi

1. Compilare APK e verificare questo abbinamento sul Moto g84.
2. Integrare servizio e associazioni nella finestra desktop UBUNDROID.
3. Aggiungere scanner QR e ricerca del PC sulla rete locale.
4. Aggiungere scelta delle cartelle consentite con Storage Access Framework: Android limita le cartelle accessibili; l’app non avrà automaticamente accesso a tutti i contenuti del telefono.
5. Implementare elenco, download, invio, spostamento e cancellazione con autorizzazione delle cartelle.
6. Sviluppare separatamente condivisione schermo e Bluetooth.

## Test sviluppatore

```bash
python3 -m unittest discover -s tests -v
```
