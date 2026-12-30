# E-Link – brukermanual

**For Python, C++ og ESP32 · E-Link 0.3-serien**

E-Link er Elektras kommunikasjonsbibliotek for programmer og enheter som skal kommunisere med hverandre over et lokalt nettverk. Biblioteket gir hver deltaker en unik **E-Link-ID** og sørger for at deltakerne finner hverandre og etablerer TCP-tilkoblinger. Programmet trenger normalt ikke å kjenne IP-adressen til den andre enheten.

Denne manualen beskriver det nye, bytes-baserte biblioteket, med utgangspunkt i kildekoden til 0.3.0. Bruk samme protokollgenerasjon på alle enhetene; den eldre JSON-baserte 0.2-serien er ikke kompatibel.

## Innhold

1. [Hva gjør E-Link?](#1-hva-gjør-e-link)
2. [Slik fungerer nettverket](#2-slik-fungerer-nettverket)
3. [Installasjon](#3-installasjon)
4. [Kom i gang](#4-kom-i-gang)
5. [Bruk i et Python-program](#5-bruk-i-et-python-program)
6. [Tekst, kommandoer og JSON](#6-tekst-kommandoer-og-json)
7. [Binærdata og filoverføring](#7-binærdata-og-filoverføring)
8. [Bruk på ESP32](#8-bruk-på-esp32)
9. [Tilkoblinger og feilhåndtering](#9-tilkoblinger-og-feilhåndtering)
10. [Funksjonsoversikt](#10-funksjonsoversikt)
11. [Nettverksinnstillinger og feilsøking](#11-nettverksinnstillinger-og-feilsøking)

## 1. Hva gjør E-Link?

E-Link kan brukes når to eller flere programmer, PC-er eller mikrokontrollere skal utveksle informasjon. Tenk på det som TCP med automatisk oppdagelse og tilkobling via navn.

| E-Link håndterer | Programmet ditt håndterer |
|---|---|
| Oppdagelse av enheter med UDP-broadcast | Hva en kommando betyr |
| Kobling mellom E-Link-ID og nettverksadresse | Formatet på data som sendes |
| Opprettelse av TCP-forbindelser | Hvor en melding eller fil begynner og slutter |
| Toveis kommunikasjon på samme forbindelse | Hva mottakeren skal gjøre med dataene |
| Automatisk gjentilkobling til ønskede enheter | Kvittering, filnavn og gjenopptak av avbrutt overføring |
| Oversikt over aktive og ønskede forbindelser | Visning og behandling av enhetsstatus |

**E-Link bestemmer ikke innholdet i kommunikasjonen.** Du kan sende tekst, boolske verdier kodet som bytes, JSON, sensorverdier, bilder, lydfiler og andre binærdata. JSON er bare ett mulig format.

### Eksempler i Elektra-systemet

- EKS Client finner EKS Server uten å ha serverens IP-adresse lagret i konfigurasjonen.
- En RFID-leser på ESP32 sender en kort-ID til EKS Server, som velger en sang eller utfører en handling.
- Et knappetrykk på en ESP32 sendes til en annen ESP32 som styrer en utgang.
- EKS Server sender en kommando til Elektra Light Controller.
- Et PC-program sender en MP3-fil til et annet program som skal lagre den.

Dette er eksempler på hva programmer kan implementere med biblioteket. E-Link selv inneholder ikke musikkavspilling, GPIO-mapping eller lysstyring.

## 2. Slik fungerer nettverket

```mermaid
flowchart LR
    A["EKS Client"] <-->|TCP / bytes| B["EKS-Server"]
    C["ESP32-RFID"] <-->|TCP / bytes| B
    D["ESP32-Lys"] <-->|TCP / bytes| B
    A -.-> U["UDP-broadcast: enheter annonserer ID og TCP-port"]
    B -.-> U
    C -.-> U
    D -.-> U
```

1. Hver deltaker starter E-Link med sin egen unike ID.
2. Biblioteket annonserer ID og lokal TCP-port via UDP-broadcast.
3. Andre E-Link-deltakere kan finne IP-adressen og porten ved å lytte på den samme UDP-søkeporten.
4. Når en deltaker har registrert en ønsket forbindelse med `add_connection()`, prøver E-Link å koble til vedkommende.
5. Etter en intern identifikasjon over TCP kan begge ender sende og motta bytes.
6. Hvis forbindelsen brytes, prøver biblioteket på nytt for ID-er som fortsatt er registrert som ønsket.

Det trengs ingen sentral E-Link-server. En EKS-server kan være en sentral deltaker fordi programmet har den rollen, ikke fordi E-Link krever det.

**Viktig:** Alle deltakere må være på et nettverk der UDP-broadcast når frem, normalt samme lokale subnett. ID-er skiller mellom store og små bokstaver og må være unike.

## 3. Installasjon

### Python på PC

Last ned en passende wheel-fil fra [E-Link-repositoriet på GitHub](https://github.com/XxD4rkNoahtorious666xX/ELink-library/releases), dersom wheels er publisert for din plattform.

En wheel inneholder den kompilerte C++-delen og Python-grensesnittet. Du trenger ikke selv å programmere i C++ for å bruke den.

| Del av filnavn | Betydning |
|---|---|
| `cp311` | CPython 3.11 |
| `cp312` | CPython 3.12 |
| `cp313` | CPython 3.13 |
| `win_amd64` | 64-bits Windows (x86-64) |
| `macosx_..._arm64` | Mac med Apple Silicon |
| `macosx_..._x86_64` | Intel-Mac |
| `macosx_..._universal2` | Mac med begge arkitekturer |
| `manylinux_...` | Linux; velg også riktig prosessorarkitektur |

Velg en faktisk publisert fil med riktig versjon, Python-versjon, operativsystem og arkitektur.

**Windows, PowerShell:**

```powershell
py -0p
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
```

Installer deretter wheel-filen. Lim inn den fullstendige stien til filen, inkludert `.whl`:

```powershell
$wheel = Read-Host "Full sti til wheel-filen (inkludert .whl)"
.\.venv\Scripts\python.exe -m pip install "$wheel"
.\.venv\Scripts\python.exe -c "from elink import ELink; print('E-Link OK')"
```

**macOS og Linux:**

```bash
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

Kjør så `python -m pip install /sti/til/fil.whl` med den faktiske wheel-stien. Test med:

```bash
python -c "from elink import ELink; print('E-Link OK')"
```

Pakken heter `elektra-elink`, mens den importeres som `elink`. Versjon og installasjonssted vises med `python -m pip show elektra-elink` i riktig virtuelt miljø.

Hvis det ikke finnes en wheel til din plattform, kan kildekoden bygges med `python -m pip install .` fra roten av repositoriet, forutsatt at C++17-kompilator og nødvendige byggeavhengigheter er installert.

For ESP32 brukes C++-biblioteket direkte. Se [kapittel 8](#8-bruk-på-esp32).

## 4. Kom i gang

Det raskeste er å teste bibliotekets innebygde kommandolinjeverktøy. Åpne to terminaler der E-Link er installert, eventuelt på to forskjellige PC-er på samme nett.

**Terminal 1 – mottaker:**

```bash
python -m elink EKS-Server --search-port 25001 --connect-port 15000
```

**Terminal 2 – klient:**

```bash
python -m elink EKS-Client EKS-Server --search-port 25001 --connect-port 15002
```

På Windows kan du bruke `.\.venv\Scripts\python.exe` i stedet for `python` dersom miljøet ikke er aktivert.

Begge skal etter noen sekunder vise at forbindelsen er opprettet og begynne å utveksle testtekst. Stopp med Ctrl+C. Prøv deretter å starte serveren igjen for å se automatisk gjentilkobling.

Eksemplene i denne manualen bruker UDP-port **25001**. Standardverdien i biblioteket er **15001**. Du kan bruke begge, men velg samme søkeport på alle deltakerne. TCP-portene kan være ulike; på samme PC må de være ulike hvis flere instanser kjører samtidig.

**Tips:** To PC-er på samme lokalnett er den mest representative testen. På én PC kan håndteringen av lokale broadcasts variere mellom operativsystemer. På Linux kan du prøve å legge til `--broadcast-ip 127.255.255.255` i begge kommandoene for en lokal test.

## 5. Bruk i et Python-program

Følgende to skript er en minimal, fungerende start. De bruker E-Link til å finne hverandre uten konfigurerte IP-adresser.

### Server – motta data

Lagre som `server.py`:

```python
from elink import ELink

node = ELink("EKS-Server", search_port=25001, connect_port=15000)

with node:
    print("Serveren er klar")
    while node.running:
        result = node.receive(timeout=1)
        if result is not None:
            sender, data = result
            print(f"Fra {sender}: {data!r}")
```

### Klient – send data

Lagre som `client.py`:

```python
from elink import ELink
from time import sleep

node = ELink("EKS-Client", search_port=25001, connect_port=15002)
node.add_connection("EKS-Server")

with node:
    while node.running:
        if node.is_connected("EKS-Server"):
            if node.send("EKS-Server", b"Hei fra klienten!\n"):
                print("Data lagt i sendekø")
        else:
            print("Venter på EKS-Server")

        # Fjern mottatte data/hendelser fra køen.
        result = node.receive(timeout=0)
        if result is not None:
            print(result)
        sleep(2)
```

Kjør `python server.py` i én terminal og `python client.py` i en annen. De kan også startes i motsatt rekkefølge.

### Hva skjer i koden?

- `ELink("EKS-Client")` gir programmet sin egen ID.
- `add_connection("EKS-Server")` forteller E-Link hvem programmet ønsker kontakt med. Funksjonen venter ikke på forbindelsen.
- `with node:` starter biblioteket og stopper det når blokken avsluttes.
- `is_connected()` forteller om forbindelsen er aktiv akkurat nå.
- `send()` legger bytes i en sendekø. `True` betyr at alle bytes ble akseptert i køen, **ikke** at mottakeren har behandlet dem.
- `receive(timeout=1)` venter inntil ett sekund på data. Den returnerer avsender-ID og en vilkårlig del av datastrømmen, eller `None`.

Python-versjonen håndterer nettverket i bakgrunnen. I et GUI kan du bruke en mottakertråd, eller jevnlig hente data med `receive_event(timeout=0)` fra en timer. Ikke bruk en blokkerende mottaksfunksjon direkte i GUI-tråden.

## 6. Tekst, kommandoer og JSON

### Tekst og enkle verdier

Send bytes direkte:

```python
node.send("EKS-Server", b"START")
node.send("EKS-Server", b"\x01")  # Eksempel på sann (1)
node.send("EKS-Server", b"\x00")  # Eksempel på usann (0)
node.send("EKS-Server", "ÆØÅ".encode("utf-8"))
```

Disse linjene viser alternative dataformater. Avsender og mottaker må være enige om formatet; ikke bland dem i én datastrøm uten å definere hvordan de skal tolkes.

### TCP er en strøm, ikke en meldingskø

Hvis du sender tekst to ganger, kan mottakeren få begge delene samtidig, eller få én del fordelt på flere mottak. For eksempel:

| Avsender | Mulig mottak |
|---|---|
| `b"START\n"`, deretter `b"STOPP\n"` | `b"START\nSTOPP\n"` |
| Samme to sendinger | `b"STA"`, deretter `b"RT\nST"`, deretter `b"OPP\n"` |

For tekstkommandoer er det ofte enklest å avslutte hver kommando med linjeskift (`\n`). Mottakeren samler bytes til en hel linje foreligger. Dekod UTF-8 først når hele teksten er samlet.

### JSON som valgfri hjelpefunksjon

JSON passer godt når du vil sende flere verdier i én kommando. Python-biblioteket har en hjelpefunksjon som legger til linjeskift etter hvert JSON-objekt (JSON Lines):

```python
ok = node.send_json("EKS-Server", {
    "command": "spill_sang",
    "song": "velkommen.mp3",
    "volume": 60
})
```

Feltnavnene er bare et eksempel. EKS Server må selv implementere hva kommandoen betyr.

Et komplett Python-program som tar imot JSON-kommandoer:

```python
from elink import ELink, JSONLinesDecoder

node = ELink("EKS-Server", search_port=25001, connect_port=15000)
decoders = {}

with node:
    while node.running:
        event = node.receive_event(timeout=1)
        if event is None:
            continue

        key = (event.sender, event.session)

        if event.kind == "connected":
            print("Tilkoblet:", event.sender)
            decoders[key] = JSONLinesDecoder()

        elif event.kind == "disconnected":
            decoders.pop(key, None)
            print("Frakoblet:", event.sender)

        elif event.kind == "data":
            decoder = decoders.setdefault(key, JSONLinesDecoder())
            try:
                for command in decoder.feed(event.data):
                    print(f"Fra {event.sender}: {command}")
                    # Her kan programmet utføre kommandoen.
            except ValueError:
                print("Ugyldig JSON fra", event.sender)
                # Avbryt strømmen for å unngå tvetydig tolkning.
                decoders.pop(key, None)
                node.disconnect(event.sender)
```

Bruk samme klient som i kapittel 5, men bytt ut `node.send(...)` med `node.send_json(...)`. JSON-mottakeren håndterer oppdeling og sammenslåing av TCP-data og har en egen parser for hver forbindelse.

På C++-siden kan programmet generere samme JSON-format selv, med ett linjeskift etter hvert objekt. Det er ikke et krav å installere et JSON-bibliotek for å bruke E-Link.

## 7. Binærdata og filoverføring

E-Link kan transportere alle byteverdier fra 0 til 255, inkludert nullbytes. Dette gjør det mulig å overføre f.eks. MP3, bilder, måledata og egen binærprotokoll.

```python
node.send("EKS-Server", bytes([0, 1, 255, 10]))
```

En fil er også en strøm av bytes. Biblioteket har ikke en innebygd filoverføringsprotokoll. To programmer kan for eksempel avtale:

1. Avsender sender nøyaktig 8 bytes som angir filstørrelsen (big-endian).
2. Avsender sender filinnholdet i mindre blokker.
3. Mottaker leser nøyaktig det antallet bytes som størrelsen angir, og lagrer filen.
4. Mottaker sender en kvittering når filen er ferdig lagret.

Dette gjør det mulig å skille en fil fra resten av strømmen uten JSON.

### Praktisk eksempel – send én fil

Eksemplet under bruker en enkel filprotokoll med kun én fil per forbindelse, maksimal størrelse 100 MiB, lokal fastsatt destinasjon, og en kvittering (`OK\n`). Det støtter ikke pause/gjenopptak, filnavn over nett eller flere samtidige filer på samme forbindelse.

**Mottaker – `fil_mottaker.py`:**

```python
from pathlib import Path
from elink import ELink

MAX_FILE = 100 * 1024 * 1024
DEST = Path("mottatt.mp3")
TEMP = Path("mottatt.mp3.part")
node = ELink("FIL-MOTTAKER", search_port=25001, connect_port=15003)

if DEST.exists() or TEMP.exists():
    raise SystemExit("Fjern eller flytt eksisterende mottaksfil først.")

session = None
header = bytearray()
remaining = None

with node:
    try:
        with TEMP.open("xb") as output:
            print("Venter på FIL-SENDER")
            while True:
                event = node.receive_event(timeout=30)
                if event is None:
                    raise TimeoutError("Ingen data eller hendelser på 30 sekunder")

                if event.sender != "FIL-SENDER":
                    continue

                if event.kind == "connected":
                    if session is not None:
                        raise ConnectionError("Forbindelsen ble erstattet")
                    session = event.session
                    continue

                if event.session != session:
                    continue
                if event.kind == "disconnected":
                    raise ConnectionError("Filoverføringen ble avbrutt")
                if event.kind != "data":
                    continue

                chunk = event.data
                if remaining is None:
                    needed = 8 - len(header)
                    header.extend(chunk[:needed])
                    chunk = chunk[needed:]
                    if len(header) < 8:
                        continue
                    remaining = int.from_bytes(header, "big")
                    if remaining > MAX_FILE:
                        raise ValueError("Filen er for stor")

                if len(chunk) > remaining:
                    raise ValueError("Mottok flere bytes enn avtalt")
                output.write(chunk)
                remaining -= len(chunk)

                if remaining == 0:
                    break

        TEMP.rename(DEST)
        if not node.send("FIL-SENDER", b"OK\n", session=session):
            raise ConnectionError("Filen er lagret, men kvitteringen feilet")
        print("Fil lagret:", DEST)
        print("La programmet kjøre til avsenderen har fått kvittering.")
        while node.running:
            node.receive_event(timeout=1)

    finally:
        TEMP.unlink(missing_ok=True)
```

**Avsender – `fil_sender.py`:**

```python
from pathlib import Path
from time import monotonic, sleep
from elink import ELink

SOURCE = Path("sang.mp3")
PEER = "FIL-MOTTAKER"
node = ELink("FIL-SENDER", search_port=25001, connect_port=15004)
node.add_connection(PEER)

def send_block(data, session):
    deadline = monotonic() + 30
    while node.get_session(PEER) == session:
        if node.send(PEER, data, session=session):
            return
        if monotonic() >= deadline:
            raise TimeoutError("Sendekøen forble full")
        sleep(0.02)
    raise ConnectionError("Forbindelsen ble avbrutt")

with SOURCE.open("rb") as source, node:
    size = SOURCE.stat().st_size
    if size > 100 * 1024 * 1024:
        raise ValueError("Filen er for stor for denne protokollen")

    deadline = monotonic() + 30
    while (session := node.get_session(PEER)) is None:
        if monotonic() >= deadline:
            raise TimeoutError("Fant ikke filmottakeren")
        sleep(0.1)

    send_block(size.to_bytes(8, "big"), session)
    while block := source.read(4096):
        send_block(block, session)

    ack = bytearray()
    deadline = monotonic() + 30
    while monotonic() < deadline:
        event = node.receive_event(timeout=1)
        if event is None or event.sender != PEER:
            continue
        if event.session != session:
            continue
        if event.kind == "disconnected":
            raise ConnectionError("Mistet forbindelse før kvittering")
        if event.kind == "data":
            ack.extend(event.data)
            if not b"OK\n".startswith(ack):
                raise ValueError("Uventet kvittering")
            if ack == b"OK\n":
                print("Mottakeren har bekreftet at filen er lagret.")
                break
    else:
        raise TimeoutError("Mottok ingen kvittering")
```

Slik tester du:

1. Legg en testfil med navnet `sang.mp3` ved siden av avsenderskriptet.
2. Start mottaker, deretter avsender.
3. Vent på kvitteringen før du avslutter mottakeren med Ctrl+C.
4. Sammenlign originalfilen og `mottatt.mp3`.

Mottakeren oppretter først en midlertidig `.part`-fil og gir den endelig navn etter at alle bytes er mottatt. Arbeid med testfiler i en egen mappe; ikke endre kildefilen mens den sendes, og ikke kjør flere mottakere mot samme fil.

E-Link har begrensede sendekøer og mottakskøer, ikke en egen fast maksimal filstørrelse. Send i f.eks. blokker på 4096 bytes og vent ved full kø. Ved avbrudd må programmet selv bestemme om hele filen skal sendes på nytt. For produksjonsbruk kan du også legge til fil-ID, SHA-256, autentisering og gjenopptak.

## 8. Bruk på ESP32

E-Link kan kjøres direkte på en ESP32 med Arduino-rammeverket. Du kan dermed bruke samme ID-baserte nettverk på PC og mikrokontrollere.

### PlatformIO

Eksempel for et vanlig ESP32 Dev Module-kort. Tilpass kortet til maskinvaren din:

```ini
[env:esp32]
platform = espressif32@6.10.0
board = esp32dev
framework = arduino
monitor_speed = 115200

build_unflags = -std=gnu++11
build_flags = -std=gnu++17

lib_deps =
    https://github.com/XxD4rkNoahtorious666xX/ELink-library.git
```

Bruk en commit eller tag med den nye E-Link-koden når du låser produksjonsversjonen. Hvis repositoriet ennå ikke inneholder den nye utgaven, legg bibliotekets kildekode i en egen mappe under prosjektets `lib/` i stedet for GitHub-avhengigheten.

### Eksempel: ESP32 som sender status til EKS Server

Lagre som `src/main.cpp`. Bytt ut Wi-Fi-navn og passord.

```cpp
#include <Arduino.h>
#include <WiFi.h>
#include <ELink.hpp>

elink::Config makeConfig() {
    elink::Config config;
    config.id = "ESP32-Test";
    config.search_port = 25001;
    config.connect_port = 15000;
    return config;
}

elink::ELink node(makeConfig());
unsigned long lastAttempt = 0;
unsigned long lastSend = 0;

void setup() {
    Serial.begin(115200);
    WiFi.mode(WIFI_STA);
    WiFi.setAutoReconnect(true);
    WiFi.begin("DITT_WIFI", "DITT_PASSORD");

    node.add_connection("EKS-Server");
}

void loop() {
    if (WiFi.status() != WL_CONNECTED) {
        if (node.running()) {
            node.stop();
        }
        delay(20);
        return;
    }

    if (!node.running()) {
        if (millis() - lastAttempt >= 5000) {
            lastAttempt = millis();
            if (node.start()) {
                Serial.println("E-Link startet");
            } else {
                Serial.println(node.last_error().c_str());
            }
        }
        delay(10);
        return;
    }

    node.poll();

    // Send en statuslinje hvert femte sekund.
    if (millis() - lastSend >= 5000) {
        lastSend = millis();
        if (node.is_connected("EKS-Server")) {
            if (!node.send("EKS-Server", "ESP32 online\n")) {
                Serial.println("Kunne ikke legge data i sendekø");
            }
        }
    }

    // Les innkomne hendelser uten å blokkere.
    while (auto event = node.receive_event()) {
        if (event->kind == elink::EventKind::Data) {
            Serial.print(event->sender.c_str());
            Serial.print(": ");
            Serial.write(
                reinterpret_cast<const uint8_t*>(event->data.data()),
                event->data.size()
            );
            Serial.println();
        }
    }

    delay(10);
}
```

Test ved å starte Python-serveren fra kapittel 5, flashe ESP32 og åpne seriell monitor med `pio device monitor`.

Du kan også sende rå sensorverdier eller knappestatus. For binærdata i C++ må bytelengden angis eksplisitt dersom dataene inneholder nullbytes:

```cpp
const uint8_t status[] = {0x01, 0x00, 0xFF};

node.send(
    "EKS-Server",
    std::string_view(
        reinterpret_cast<const char*>(status),
        sizeof(status)
    )
);
```

**Forskjell fra Python:** C++-motoren på ESP32 må drives med `node.poll()` regelmessig. Unngå lange blokkerende forsinkelser i hovedløkken. Kall `start()` først når nettverket er tilgjengelig. Wi-Fi-tilkobling og gjentilkobling håndteres av selve ESP32-programmet.

## 9. Tilkoblinger og feilhåndtering

### Ønskede og aktive tilkoblinger

```python
node.add_connection("ESP32-Lys")
node.add_connection("EKS-Server")

print(node.get_wanted_connections())
print(node.get_connections())
print(node.is_connected("ESP32-Lys"))
```

| Begrep | Betydning |
|---|---|
| Ønsket forbindelse | ID som programmet har bedt E-Link om å holde kontakt med |
| Aktiv forbindelse | ID som har en etablert forbindelse akkurat nå |
| Oppdaget enhet | ID som er annonsert via UDP, selv om ingen TCP-forbindelse er etablert |

`get_connections()` viser **bare aktive forbindelser**. Den inneholder også enheter som har koblet til deg på eget initiativ. Det er ikke en liste over alle enheter på lokalnettet. Den verifiserte 0.3.0-utgaven tilbyr ingen offentlig funksjon for å hente alle oppdagede ID-er; for en komplett nettverksoversikt må f.eks. E-Link Manager også ha tilgang til oppdagelsesdata.

Hvis serveren registrerer klienten som ønsket, vil serveren også forsøke å koble til den. Det er som regel tilstrekkelig at én av de to registrerer den andre.

```python
node.disconnect("ESP32-Lys")
```

Dette fjerner den lokale ID-en fra ønsket-listen og lukker eventuell aktiv forbindelse. Motparten kan likevel koble til igjen dersom den fortsatt ønsker forbindelsen.

### Tilkoblingshendelser

`receive_event()` gir en mer detaljert oversikt enn `receive()`:

```python
event = node.receive_event(timeout=0)

if event is not None:
    if event.kind == "connected":
        print("Online:", event.sender)
    elif event.kind == "disconnected":
        print("Offline:", event.sender)
    elif event.kind == "data":
        print("Data:", event.sender, event.data)
```

En hendelse inneholder `kind`, `sender`, `session` og `data`. Session-ID-en er lokal og endres når en TCP-forbindelse opprettes på nytt.

Velg enten `receive()` eller `receive_event()` som programmets primære mottaksfunksjon. De leser fra samme kø, ikke to uavhengige køer. Tøm mottakskøen regelmessig også i apper som hovedsakelig sender.

### Når en forbindelse blir brutt

- E-Link prøver å opprette ønskede forbindelser på nytt automatisk.
- Biblioteket bruker TCP keepalive der nettverksplattformen støtter det. Det betyr ikke at gjentilkobling skjer innen en bestemt tid eller at motpartens programlogikk fungerer.
- Data som er lagt i sendekø, men ikke mottatt før bruddet, kan gå tapt.
- For en kritisk kommando bør applikasjonen sende en egen kvittering, eventuelt med en unik kommando-ID for å unngå dobbelt utførte handlinger.
- For en fil eller sammensatt kommando bør mottakeren resette delvis mottatte data ved frakobling.

`get_session()` og det valgfrie `session=`-argumentet gjør det mulig å sikre at en videre sending fortsatt tilhører samme forbindelse:

```python
session = node.get_session("EKS-Server")
if session is not None:
    accepted = node.send("EKS-Server", b"STATUS\n", session=session)
```

`send()` kan returnere `False` hvis mottakeren ikke er tilkoblet, sendekøen er full, størrelsen overskrider en køgrense eller session-ID-en ikke lenger er gyldig.

## 10. Funksjonsoversikt

### Python

| Funksjon | Resultat / formål |
|---|---|
| `ELink(id, ...)` | Opprett en lokal deltaker |
| `start()` | Start nettverksmotoren; `True` ved ny oppstart |
| `stop()` | Lukk forbindelser og tøm køer; ønsket-listen beholdes |
| `add_connection(id)` | Registrer ønsket forbindelse |
| `disconnect(id)` | Fjern ønsket forbindelse og lukk aktiv forbindelse hvis den finnes |
| `is_connected(id)` | Sjekk om forbindelsen er aktiv |
| `get_connections()` | Liste med aktive ID-er |
| `get_wanted_connections()` | Liste med ønskede ID-er |
| `get_session(id)` | Session-ID for aktiv forbindelse, ellers `None` |
| `send(id, data, session=None)` | Legg bytes i sendekø; returnerer boolsk verdi. `session` gis som nøkkelord |
| `send_json(id, value, session=None)` | Send UTF-8 JSON med linjeskift; valgfri hjelpefunksjon |
| `receive(timeout=None)` | `(sender, bytes)` eller `None`; hopper over tilkoblingshendelser |
| `receive_event(timeout=None)` | Hendelse eller `None` |
| `node.running` | Om motoren kjører |
| `node.elinkID` | Lokal E-Link-ID |
| `node.last_error` | Siste registrerte nettverksfeil |
| `JSONLinesDecoder().feed(data)` | Liste med ferdige JSON-verdier fra mottatte bytes |

Timeout: `None` venter til data/hendelse eller stopp; `0` sjekker uten å vente; et positivt tall angir sekunder.

### C++ / ESP32

```cpp
#include <ELink.hpp>
```

C++-biblioteket tilbyr tilsvarende tilkoblingsfunksjoner, med disse viktige forskjellene:

| Funksjon | C++ |
|---|---|
| Konfigurasjon og opprettelse | `elink::Config` og `elink::ELink node(config)` |
| Nettverksbehandling | `node.poll()` (kalles ofte på ESP32) |
| Send | `node.send(id, std::string_view, session)`; session 0 betyr ingen kontroll |
| Motta | `node.receive()` gir `std::optional<elink::Message>` |
| Hendelser | `node.receive_event()` gir `std::optional<elink::Event>` |
| Mottatte bytes | `event->data` er en `std::string` som kan inneholde nullbytes |
| Status | `node.running()`, `node.id()`, `node.last_error()` |

På vanlig desktop-C++ finnes også et `DesktopELink`-grensesnitt som driver motoren i bakgrunnen. Konsulter headerne i kildekoden dersom du bygger et rent C++-program på PC.

## 11. Nettverksinnstillinger og feilsøking

### Standardinnstillinger

| Innstilling | Standard | Betydning |
|---|---:|---|
| `network_broadcast_ip` | 255.255.255.255 | IPv4-adresse for oppdagelse |
| `connect_port` | 15000 | Enhetens lokale TCP-lytteport |
| `search_port` | 15001 | Felles UDP-port for oppdagelse |
| `broadcast_interval` | 5 s | Intervall mellom UDP-annonser |
| `connect_timeout` | 2 s | Timeout for forsøk på TCP-tilkobling |
| `handshake_timeout` | 5 s | Timeout for utveksling av identitet |
| `keepalive_idle` | 5 s | Ønsket inaktiv tid før TCP keepalive-prober |
| `keepalive_interval` | 5 s | Ønsket intervall mellom TCP keepalive-prober |
| `keepalive_count` | 3 | Ønsket antall ubesvarte prober |

Keepalive-innstillinger kan avvike på forskjellige plattformer. C++ bruker `broadcast_ip`, og tidsintervaller for oppdagelse og handshakes har `_ms`-suffiks.

### Standard køgrenser

| Ressurs | PC / Python | ESP32 |
|---|---:|---:|
| Maksimalt antall forbindelser (inkludert ventende) | 64 | 4 |
| Sendekø per mottaker | 1 MiB | 16 KiB |
| Samlet mottakskø (bytes) | 4 MiB | 24 KiB |
| Mottakshendelser | 2048 | 128 |

Verdiene kan justeres med `max_connections`, `max_send_bytes`, `max_receive_bytes` og `max_receive_events`. Dette er køgrenser, ikke maksimal filstørrelse eller et løfte om at enheten har tilstrekkelig RAM.

### Vanlige problemer

| Problem | Hva du bør kontrollere |
|---|---|
| `No module named elink` | Installer pakken med samme Python som du starter programmet med. |
| `not a supported wheel on this platform` | Feil Python-versjon, operativsystem eller prosessorarkitektur i wheel-filen. |
| `Address already in use` | En annen instans bruker porten. Gi lokale TCP-lyttere ulike porter. |
| `WinError 10013` | Kontroller brannmur, portkonflikt eller reserverte porter. Prøv annen ledig UDP-/TCP-port; alle deltakere må ha samme UDP-søkeport. |
| Enheten blir ikke tilkoblet | Kontroller ID, felles søkeport, protokollversjon og at UDP-broadcast når fram. |
| Bare én enhet vises | `get_connections()` viser aktive TCP-forbindelser, ikke alle oppdagede enheter. |
| `send()` returnerer `False` | Sjekk forbindelse, session og størrelse på data. Del opp store sendinger og vent på ledig kø. |
| JSON kan ikke leses | Bruk `JSONLinesDecoder` og separate parsere per session. Unngå `json.loads()` direkte på et TCP-mottak. |
| ESP32 svarer ikke | Kontroller Wi-Fi, `node.start()`, hyppige `node.poll()` og eventuell blokkering i `loop()`. |
| Enheter på ulike nett finner ikke hverandre | Vanlig UDP-broadcast går normalt ikke mellom subnett, VLAN eller isolerte gjestenett. |

Ved feilsøking bør du tillate innkommende UDP på valgt søkeport og TCP på enhetens lokale lytteport i brannmuren for det betrodde lokalnettet.

### Sikkerhet

E-Link-ID er et navn, ikke en autentisert identitet. Den beskrevne bibliotekutgaven krypterer ikke trafikken og autentiserer ikke motparten. Bruk E-Link på et betrodd lokalnett og ikke videresend portene direkte fra internett. Dersom kommandoer styrer fysisk utstyr eller andre kritiske funksjoner, må programmet validere avsendere og kommandoer samt definere sikker oppførsel ved tapt forbindelse.

---

## Kort oppsummert

```python
from elink import ELink

node = ELink("Min-Enhet", search_port=25001)
node.add_connection("EKS-Server")

with node:
    while node.running:
        result = node.receive(timeout=1)
        if result is not None:
            sender, data = result
            print(sender, data)
```

**E-Link tar hånd om hvordan enhetene finner og kobler seg til hverandre. Du bestemmer hva de skal kommunisere.**
