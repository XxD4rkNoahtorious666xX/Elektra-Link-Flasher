# Elektra E-Link Manager 2.2.0

PySide6-desktopprogram for Windows med E-Link-installasjon, USB-oppsett og
nettverksoversikt. Kjør `start.bat` for å installere avhengigheter og starte
programmet. Python 3.11/3.12 anbefales. Kjør `build.bat` for å bygge
Windows-EXE (PyInstaller onedir, distribuer hele dist-mappen).

## Ikon, palett og installasjonsprogram

Alle appfarger ligger i `palette.py`. Endre hexverdiene der og start
programmet på nytt. Det innebygde E-Link-webgrensesnittet har fortsatt
sin egen CSS som leveres av firmwaren.

Når du lager ikonet, legg `ELink.ico` i prosjektroten ved siden av main.py.
Anbefalt ICO med størrelsene 16, 24, 32, 48, 64, 128 og 256 px. Ved
oppstart brukes ikonet i vinduet og sidepanelets merke. Ved bygging
legges det også inn i EXE og installasjonsprogram, og Windows-snarveiene
bruker EXE-ikonet. Uten filen bygger og kjører programmet med standardikon.

Kjør `build.bat` på Windows. Hvis Inno Setup 6 eller 7 er installert, bygges
også `setup/Elektra_E-Link_Manager_Setup.exe`. Installer for å få snarvei
på skrivebordet og i Start-meny. For å feste til oppgavelinjen, start
programmet, høyreklikk ikonet og velg Fest til oppgavelinjen. Programmet
har stabil Windows AppUserModelID, og installasjonsprogrammet setter samme
ID på snarveiene. Windows kan cache gamle ikoner; løsne og fest på nytt
etter at ikonet er byttet og programmet er bygget på nytt.

## Installasjon

Koble ESP32 til USB, velg port hvis flere er tilgjengelige, og trykk Download.
Programmet identifiserer ESP32/ESP32-S3/ESP32-C3 og velger nyeste aktive
kompatible E-Link-utgave i firmware.json fra GitHub-repoet
XxD4rkNoahtorious666xX/Elektra-Link-Firmware, laster ned, validerer SHA256
og størrelse hvis oppgitt, flasher og starter enheten på nytt. Full BIN kan
overskrive eksisterende konfigurasjon. Ingen tvungen sletting av hele flash
eller overstyring av Secure Boot/Flash Encryption i enkel modus.

## Webgrensesnitt over USB (nytt i v2.1)

E-Link leverer samme HTML, CSS, JavaScript og API som ved Wi-Fi. Manager
starter en lokal HTTP-bro på 127.0.0.1 med tilfeldig ledig port, og viser
siden med Qt WebEngine i den samme applikasjonen. Nettverkstilgang på
ESP32 er ikke nødvendig. Wi-Fi-tilkoblede enheter vises i samme nettleserside.

### Installer firmwaretillegget én gang

Pakk ut Manager. Åpne PowerShell i Manager-mappen og kjør:

```powershell
py firmware_patch\apply_patch.py "C:\Users\noah\OneDrive\Skrivebord\elink"
```

Tilpass stien til mappen som inneholder firmwareprosjektets platformio.ini.
Skriptet er laget for den tilgjengelige E-Link v0.2.0-kilden og det tidligere
USB-tillegget. Det installerer/oppgraderer include/elink_usb.h og legger til
include/elink_web_transport.h. I src/main.cpp registreres API-rutene for
begge transportene. Eksisterende API-logikk, mDNS og konfigurasjon beholdes.
Hvis kildekoden har ukjente endringer eller manglende kodeankre, stopper
skriptet før endringer. Send i så fall oppdatert kildekode for en tilpasset
patch. Ikke erstatt hele firmwareprosjektet med en gammel versjon.

Skriptet lager .elink-webusb-backup/ med originalene. Behold den lokalt og
ikke inkluder den i git-commit. Eksisterende GitHub Actions, firmware.json,
versjoner og release-tagger endres ikke.

Åpne PlatformIO Core CLI i firmwareprosjektet. Bygg og flash uten å slette
hele flashminnet:

```powershell
pio run -e esp32 -t upload
```

Bygg og test også de andre miljøene hvis du bruker ESP32-S3 eller ESP32-C3.
Publiser med din eksisterende GitHub Actions-workflow når du har testet.
Manager må ikke ha COM-porten åpen samtidig som PlatformIO/flasher bruker
den. USB-porten må være den serieporten som Serial er koblet til (UART/native
USB CDC avhenger av kort).

### Bruk

1. Start Manager med start.bat. Avhengigheten PySide6 omfatter Qt WebEngine.
2. Koble ESP32 til USB, åpne USB-konfigurasjon og trykk Koble til.
3. Ny firmware åpner webgrensesnittet automatisk inne i Manager.
   Ved aktivert adminpassord kommer et innloggingsvindu (bruker admin).
4. Bruk de samme sidene for oversikt, innganger, nettverk og system.
   Endringer sendes til ESP32 og lagres via samme API som Wi-Fi-grensesnittet.
   Ingen Wi-Fi-tilkobling er nødvendig for å endre innstillinger, men en
   kommando til EKS krever fortsatt fungerende Wi-Fi.
5. Hvis ESP-en starter på nytt, vent noen sekunder og trykk Last inn på nytt.
   Hvis serieporten forsvinner, koble fra og koble til igjen. Trykk også
   Last inn på nytt etter endring av adminpassordet.
6. Seriell monitor ligger nå på egen side. Bytt dit ved behov. Koble fra før flashing.
7. Det gamle konfigurasjonsskjemaet med Innstillinger/Innganger er fjernet.
   Eldre firmware uten USB-web må oppdateres for å konfigurere over USB.
   Seriell monitor fungerer også uten USB-protokollen.

### Protokoll og sikkerhet

USB-protokollen bruker 115200 baud og linjer med prefiks ELINK/1 og JSON.
Ny op web tar method, path, offset (for komprimerte webfiler), og body for
skriving. hello annonserer web=1. Svar har samme id, HTTP-status og JSON-body,
eller blokker på opptil 1024 byte av de faktiske gzip-filene i firmware.
Bare definerte web-ruter kan aksesseres via broen. API-skriving krever
X-ELink, og adminpassordet kontrolleres på enheten akkurat som over Wi-Fi.
Den lokale broen avviser andre vertsnavn, kjente cross-origin-forespørsler,
og er ikke tilgjengelig fra lokalnettet. Lokale programmer kan imidlertid
koble til broen; aktiver adminpassord om nødvendig. USB og vanlig E-Link
HTTP er ikke kryptert. Ingen webfiler lagres permanent i Manager.

## Nettverk

Nettverk-siden søker etter _elink._tcp og _http._tcp via mDNS på IPv4
og kontrollerer E-Link /api/status. Viser enhetsnavn, IP, hostname, brikke,
firmware og status. Passordbeskyttede gamle enheter identifiseres med
E-Link HTTP realm og mDNS-vertsnavn; det konfigurerte visningsnavnet
krever ny mDNS-tjeneste eller åpnet HTTP-status. Dobbeltklikk på en
enhet for å åpne webgrensesnittet inne i Manager. Søk kan gjentas hvert 15. sekund.
Manuell IPv4-oppslag via Finn IP er tilgjengelig hvis mDNS ikke virker.
Søkene gjelder tilgjengelig lokalt nettverk; VLAN, brannmur og klientisolasjon
kan hindre oppdagelse. Ingen automatisk portskanning av hele subnettet.

## Avansert

Hent egen manifestfil eller URL, velg release, legg til lokale BIN-filer
med flashadresse, velg baudrate, les enhetsinfo eller slett flashminne.
Sletting krever bekreftelse og fjerner all firmware og lagrede data.

## Tester

```powershell
py -m unittest discover -s tests -v
```

Tester dekker manifest, SHA256, automatisk chip/matching, USB-innramming,
HTTP-broen med simulert serieport (assets, konfigurasjon, omstart, autentisering,
feil og avvisning av cross-origin), og firmwarepatch. 26 tester bestått.
GUI og firmware må fortsatt bygges/testes med PySide6, PlatformIO og
fysisk ESP32. Kjør gjerne start.bat før bygging av Windows-EXE.
