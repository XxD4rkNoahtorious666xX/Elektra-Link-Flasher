# E-Link Manager
**Brukermanual · Elektra**

E-Link Manager er et Windows-program for å installere, konfigurere og finne E-Link-enheter. Programmet samler firmwareinstallasjon, nettverksoppdagelse, konfigurasjon over USB og lokalnett, seriell feilsøking og nedlasting av E-Link-bibliotek i ett grensesnitt.

Du trenger ikke kunne programmere en ESP32 for å ta i bruk en ferdig E-Link-enhet.

## 1. Hva brukes E-Link Manager til?

| Oppgave | Hva Manageren gjør |
|---|---|
| Klargjøre en ny ESP32 | Identifiserer brikken, henter kompatibel firmware og installerer den over USB. |
| Endre innstillinger | Åpner enhetens eget webgrensesnitt, også over USB uten Wi-Fi når firmwaren støtter dette. |
| Finne enheter | Viser E-Link-enheter som annonserer seg på lokalnettet, også uten TCP-forbindelse til Manageren. |
| Kontrollere et oppsett | Gir tilgang til enhetsinformasjon, nettverksinnstillinger og enhetens konfigurasjon. |
| Feilsøke | Viser seriell logg og resultatet av firmwareinstallasjonen. |
| Utvikle nye E-Link-programmer | Laster ned Python-bibliotek og C++-kildepakker fra E-Link-utgivelser på GitHub. |

### Hvordan henger E-Link sammen?

- **E-Link-biblioteket** håndterer nettverksoppdagelse, forbindelser og meldinger mellom E-Link-programmer og enheter.
- **E-Link-firmware** er programvaren som kjører på ESP32 og gjør kortet til en selvstendig E-Link-enhet.
- **E-Link Manager** brukes til å installere og administrere enhetene.
- **Elektra Launcher** brukes til å installere og oppdatere PC-programmer, deriblant Manager.

Manageren er **ikke en sentral server** som alle enhetene må være koblet til. E-Link-enheter kan kommunisere med hverandre direkte, for eksempel en ESP32 med en knapp som sender en melding til EKS Server. Når enhetene er konfigurert, kan Manageren lukkes uten at dette i seg selv stopper kommunikasjonen mellom dem.

## 2. Før du begynner

Du trenger:

- En Windows-PC med E-Link Manager installert.
- En ESP32, ESP32-S3 eller ESP32-C3 som har en kompatibel E-Link-firmwareutgivelse, dersom du skal installere firmware.
- En USB-kabel med dataoverføring og eventuelt driver for kortets USB-til-seriell-brikke.
- Internett for å laste ned firmware og bibliotek fra GitHub.
- Tilgang til samme lokalnett som enhetene du vil oppdage over nettverket.

Installer Manager via Elektra Launcher dersom programmet er tilgjengelig der, eller bruk Managerens Windows-installasjonsprogram. Start deretter E-Link Manager fra Start-menyen eller skrivebordet. Det ferdig installerte programmet har med sine nødvendige kjøretidsavhengigheter; du trenger ikke sette opp et eget Python-miljø for vanlig bruk.

## 3. Oversikt over programmet

| Side | Når bruker du den? |
|---|---|
| **Installasjon** | Førstegangsinstallasjon eller oppdatering av E-Link-firmware. |
| **USB-konfigurasjon** | Oppsett av en ESP32 uten nettverk eller endring av nettverksinnstillinger via kabel. |
| **Nettverk** | Finne E-Link-enheter på lokalnettet. |
| **Webgrensesnitt** | Endre innstillinger på valgt enhet over USB eller lokalnett. |
| **Biblioteker** | Laste ned E-Link til egne utviklingsprosjekter. |
| **Seriell monitor** | Lese meldinger og feillogger fra en USB-tilkoblet enhet. |
| **Avansert** | Velge bestemte firmwareversjoner, lokale BIN-filer, flashadresser og vedlikeholdsoperasjoner. |

Statuslinjen nederst viser tilstand for USB, seriell monitor, webgrensesnitt, nettverkssøket og tilgjengelige COM-porter. Nettverkstallet viser antall enheter funnet ved siste søk, ikke antall aktive TCP-forbindelser.

## 4. Installer E-Link på en ESP32

Dette er den anbefalte fremgangsmåten for en ny enhet.

1. Koble ESP32 til PC-en med USB.
2. Åpne **Installasjon**.
3. Velg riktig COM-port. Manager velger automatisk når den kan identifisere en entydig port.
4. Trykk **Download**.
5. Vent til installasjonen er ferdig. Ikke koble fra USB under skrivingen.
6. Gå til **USB-konfigurasjon** for å sette opp enheten.

Manageren identifiserer brikketypen, leser firmwarekatalogen fra GitHub, velger nyeste aktive kompatible utgivelse, laster ned firmwarekomponentene, kontrollerer SHA-256 og oppgitt filstørrelse, skriver filene til riktig flashadresse og starter normalt ESP32 på nytt.

Bruk **Vis detaljer** for å følge installasjonsloggen eller undersøke en feil.

> **Viktig:** Installasjonen kan overskrive eksisterende innstillinger, selv uten at hele flashminnet slettes. Noter eller ta vare på viktig konfigurasjon før du oppdaterer en enhet som er i drift. Sørg for at fysiske utganger og tilkoblede systemer er i sikker tilstand før oppdatering eller testing.

Hvis kortet ikke går inn i programmeringsmodus automatisk, kan enkelte modeller kreve at du holder BOOT inne mens kortet resettes med EN/RESET. Fremgangsmåten varierer med kortet. Slipp BOOT når programmeringsforbindelsen er etablert. Se detaljloggen først.

## 5. Konfigurer en enhet via USB

Bruk USB-konfigurasjon når enheten nettopp er installert, ikke er på Wi-Fi, har feil nettverksinnstillinger eller har en ukjent IP-adresse.

1. Åpne **USB-konfigurasjon**.
2. Velg COM-port.
3. Trykk **Koble til**.
4. Manageren identifiserer enheten og åpner webgrensesnittet automatisk hvis firmware støtter USB-web. Du kan også trykke **Åpne webgrensesnitt**.
5. Endre aktuelle innstillinger i enhetens eget grensesnitt og lagre på enheten.
6. Vent ved eventuell omstart. Bruk **Last inn på nytt**, eller koble fra og til på nytt hvis COM-porten forsvinner.
7. Trykk **Koble fra USB** når arbeidet er ferdig.

### Et typisk førstegangsoppsett

I firmwaregrensesnittet kan du, avhengig av firmwareversjon:

- Angi et beskrivende enhetsnavn og eventuelt vertsnavn.
- Angi en E-Link-ID som andre E-Link-enheter kan finne og bruke.
- Velge Wi-Fi-nettverk og skrive inn passord.
- Angi samme UDP-søkeport som resten av E-Link-systemet (normalt **25001** i Elektra).
- Sette opp innganger, utganger og meldingsmål, slik firmwaren støtter.
- Konfigurere administratorpassord.

Lagre innstillingene, og kontroller under **Nettverk** at enheten dukker opp etter at den har koblet seg til Wi-Fi.

**USB krever ikke fungerende Wi-Fi for selve konfigurasjonen.** Manageren formidler webgrensesnittet lokalt over serieforbindelsen. Enheten trenger likevel en fungerende nettverkstilkobling for å kommunisere med andre E-Link-enheter.

Eldre firmware uten USB-webstøtte må oppdateres før dette oppsettet kan brukes. Seriell logging kan fortsatt være tilgjengelig.

## 6. Finn alle E-Link-enheter på nettverket

Åpne **Nettverk** for å se hvilke E-Link-enheter som annonserer seg i lokalnettet.

1. Koble PC og mål-enhetene til et nettverk der lokal UDP-trafikk mellom dem er tillatt.
2. Kontroller **Søkeport (UDP)**. Standardporten i Manager er **25001**.
3. Trykk **Oppdater**, og vent til søket avsluttes.
4. La **Automatisk oppdatering** stå på dersom du vil ha jevnlige søk. Manageren forsøker å søke omtrent hvert 15. sekund.
5. Velg en enhet for å se opplysningene. Bruk **Åpne webgrensesnitt** hvis enheten tilbyr et bekreftet webgrensesnitt.

### Hva oppdages?

E-Link-biblioteket lytter etter E-Link-annonseringer over UDP. Dette gjør at Manageren kan finne både ESP32-er og PC-programmer som EKS Server og Client, forutsatt at de sender kompatible annonseringer.

Enhetene trenger ikke være koblet til Manageren. De kan være koblet til hverandre, ha en aktiv TCP-forbindelse til et annet program eller ikke ha noen TCP-forbindelser i det hele tatt.

| Felt | Betydning |
|---|---|
| Navn | Enhetens visningsnavn, eller E-Link-ID når annet navn ikke er tilgjengelig. |
| E-Link-ID | Identiteten som brukes i E-Link-kommunikasjon. |
| IP-adresse | Enhetens IPv4-adresse. |
| Vertsnavn | Nettverksnavnet som rapporteres av enheten. |
| Brikke | Rapporterende maskinvare, for eksempel ESP32. |
| Firmware | Enhetens rapporterte firmwareversjon. |
| Status | Status fra siste oppdagelse eller tilgjengelig enhetsinformasjon. |

PC-programmer uten HTTP-grensesnitt kan ha tomme felt for brikke, vertsnavn og firmware. Det er normalt. De kan fortsatt vises som **E-Link oppdaget**, uten at knappen for webgrensesnitt er aktiv.

### Hvis en enhet ikke vises

- Kontroller at programmet eller ESP32 faktisk kjører og annonserer E-Link.
- Alle enhetene du vil oppdage via E-Link må bruke den samme UDP-søkeporten som Manager.
- Sjekk at protokoll-/bibliotekversjonene er kompatible. Managerens passive oppdagelsesfunksjon er innført i bibliotekversjon 0.3.1.
- Gjentatt søk kan hjelpe hvis broadcast-pakker går tapt.
- Brannmur, VLAN, gjestenett og Wi-Fi-klientisolasjon kan hindre oppdagelse. Bruk av et annet subnett eller VPN er ingen garanti for at broadcast kommer fram.
- Manageren bruker også mDNS som alternativ for kompatible eldre ESP-enheter.

Kjenner du IP-adressen til en ESP med E-Link-webgrensesnitt, kan du skrive inn denne og trykke **Finn IP**. Dette forsøker å bekrefte enheten via HTTP; det er ikke en generell søkefunksjon for PC-programmer uten webgrensesnitt.

Oppdagelse er ikke det samme som en fullstendig nettverksinventarliste eller kontinuerlig overvåking av alle TCP-forbindelser. Resultatet bygger på mottatte annonseringer og enhetsinformasjon ved siste søk.

## 7. Endre innstillinger over lokalnettet

For en allerede Wi-Fi-tilkoblet ESP32 trenger du normalt ikke USB.

1. Åpne **Nettverk**.
2. Velg enheten.
3. Trykk **Åpne webgrensesnitt**, eller dobbeltklikk på raden.
4. Logg inn med administratoropplysninger dersom enheten krever det.
5. Endre og lagre innstillingene i enhetens grensesnitt.
6. Bruk **Last inn på nytt** hvis siden ikke oppdateres.

Dette er det samme firmwarebaserte webgrensesnittet som brukes over USB. Nøyaktige menyer, funksjoner og lagringsknapper avhenger av firmwareversjonen.

Hvis du endrer Wi-Fi eller IP-innstillinger, kan enheten forsvinne fra oversikten midlertidig. Søk på nytt, eller bruk USB-konfigurasjon dersom forbindelsen ikke kommer tilbake.

## 8. Bruk seriell monitor til feilsøking

Seriell monitor viser meldinger fra ESP32, eksempelvis oppstart, nettverkstilkobling, E-Link-hendelser og feilmeldinger som firmware skriver til serieporten.

1. Koble ESP32 til USB.
2. Åpne **Seriell monitor**.
3. Velg COM-port og trykk **Koble til monitor**.
4. La **Vis seriell logg fortløpende (115200 baud)** stå på.
5. Gjenskap problemet og les loggen. Bruk **Tøm logg** før en ny test om ønskelig.
6. Trykk **Koble fra** før flashing eller hvis du skal bytte til en ny USB-konfigurasjonsøkt.

Hvis du allerede har en aktiv kompatibel USB-konfigurasjonsøkt, kan du gå til monitorsiden for å se loggen uten å åpne en ny port.

Bare én applikasjon eller forbindelse bør bruke samme COM-port om gangen. Lukk derfor også eventuelle serielle monitorer i VS Code, PlatformIO eller andre programmer.

## 9. Last ned E-Link-biblioteket

Siden **Biblioteker** er beregnet på utviklere som vil bruke E-Link i egne Python-, C++- eller ESP32-prosjekter. Du trenger ikke laste ned biblioteket for å bruke en vanlig ferdig installert Manager.

1. Åpne **Biblioteker** og vent til GitHub-utgivelsene er hentet.
2. Velg versjon.
3. Velg filter, for eksempel **Python (.whl)** eller **C++ / kildekode**.
4. Velg ønsket fil og trykk **Last ned valgt fil**.
5. Velg lagringsmappe.
6. Bruk **Åpne nedlastingsmappe** når nedlastingen er ferdig.

**Oppdater** henter utgivelseslisten på nytt. Forhåndsutgivelser vises når avkryssingen for dette er aktivert. Om listen er tom, kontroller at biblioteket har publiserte GitHub Releases. Filer som bare finnes som Actions-artifacts, er ikke automatisk tilgjengelige her.

SHA-256 kontrolleres for bibliotekfiler når GitHub oppgir en slik kontrollsum.

### Python: installer en wheel-fil

En `.whl`-fil er en ferdig pakket Python-modul. Velg filen som passer Python-versjonen og plattformen i **prosjektets eget miljø**:

| Filendelse i navnet | Typisk målmiljø |
|---|---|
| `cp312-cp312-win_amd64.whl` | CPython 3.12, 64-bits Windows |
| `cp313-cp313-win_amd64.whl` | CPython 3.13, 64-bits Windows |

Åpne PowerShell i utviklingsprosjektet. Hvis prosjektet har et aktivt virtuelt miljø, sjekk versjonen:

```powershell
python --version
python -m pip --version
```

Eksempel på installasjon av en nedlastet Windows-wheel for Python 3.13:

```powershell
python -m pip install "C:\sti\til\elektra_elink-0.3.1-cp313-cp313-win_amd64.whl"
python -m pip show elektra-elink
```

Erstatt eksempelstien og filnavnet med den faktiske filen. Bruk `--force-reinstall` bare hvis du med hensikt vil reinstallere samme versjon. Ved «not a supported wheel» må wheel-filen passe Python-versjonen, plattformen og prosessorarkitekturen.

C++-kildepakker kan pakkes ut og integreres i et C++- eller PlatformIO-prosjekt etter bibliotekets egen brukermanual. En Python-wheel brukes ikke direkte i ESP32-firmware.

**Nedlasting er ikke installasjon.** Biblioteksiden endrer ikke Python-miljøet ditt, oppdaterer ikke biblioteket som er innebygd i Managerens EXE, og oppdaterer ikke andre Elektra-programmer automatisk.

## 10. Avansert flashing

Bruk **Avansert** når vanlig installasjon ikke dekker behovet.

### Installer en bestemt firmwareutgave

1. Velg COM-port.
2. Kontroller katalogadressen og trykk **Hent katalog**.
3. Velg ønsket firmwareversjon for riktig brikke.
4. Trykk **Flash valgt release** og bekreft.

Katalogen angir brikketype, baudrate, filer, flashadresser og SHA-256.

### Installer lokale BIN-filer

1. Velg korrekt COM-port, brikketype og baudrate.
2. Trykk **Legg til BIN** for hver fil.
3. Oppgi den nøyaktige flashadressen fra firmwarebygget for hver fil.
4. Kontroller filene og adressene. Velg **Flash lokale filer** og bekreft.

Ikke gjett flashadressene. En komplett firmwarepakke kan bestå av bootloader, partisjonstabell, applikasjon og andre komponenter. Adressene avhenger av brikke og byggekonfigurasjon.

**Les enhetsinfo** kjører en identifikasjonsoperasjon. **Slett flashminne** og **Slett hele flashminnet først** brukes bare når det er nødvendig: de kan fjerne all firmware, Wi-Fi-innstillinger og andre lagrede data. Sørg for å ha korrekt firmware og konfigurasjon tilgjengelig før du gjør dette.

## 11. Eksempel: sette en E-Link-knapp i drift

Dette eksempelet illustrerer en mulig arbeidsflyt, forutsatt firmware med støtte for innganger og meldingsmål.

1. Installer E-Link på en ESP32 fra **Installasjon**.
2. Åpne enheten i **USB-konfigurasjon**, gi den en unik ID, for eksempel `Kontor-Knapp-01`, og konfigurer Wi-Fi.
3. Sett søkeporten til 25001 dersom det er porten resten av E-Link-systemet bruker.
4. Sett opp en inngang med riktig GPIO og ønsket knappetype i firmwaregrensesnittet. Angi mottakerens E-Link-ID og den meldingstypen mottakeren forventer.
5. Start EKS Server eller et annet kompatibelt mottakerprogram.
6. Gå til **Nettverk**. Kontroller at både knappen og mottakeren vises.
7. Test mot et ufarlig testmål, og les seriell logg eller mottakerens logg for å bekrefte at meldingen kommer fram.
8. Når oppsettet fungerer, kan Manageren kobles fra. Enhetene kommuniserer direkte så lenge de er i drift og nettverket fungerer.

Synlighet i nettverkslisten beviser at annonsering er mottatt, ikke at den valgte kommandoen eller TCP-forbindelsen fungerer.

## 12. Vanlige problemer

| Problem | Forsøk dette |
|---|---|
| Ingen COM-port | Prøv en datakabel, annen USB-port og riktig driver. Se etter porten i Enhetsbehandling. |
| COM-port opptatt | Koble fra i Manager, eller lukk annet program som bruker porten. |
| Download mislykkes | Åpne detaljloggen. Sjekk internett, kortets programmeringsmodus, USB-forbindelsen og publisert firmware for brikketypen. |
| Ingen enheter på nettverkssiden | Sjekk felles UDP-port 25001, aktive annonseringer, kompatible bibliotekversjoner og lokale nettverksregler. |
| En ESP32 vises, men ikke EKS/Client | Kontroller at EKS/Client kjører en kompatibel E-Link-versjon, faktisk starter annonsering og bruker samme søkeport. |
| Webgrensesnittknappen er deaktivert | Enheten er oppdaget via E-Link, men har ikke et bekreftet HTTP-grensesnitt. Dette er vanlig for PC-programmer. |
| Websiden åpnes ikke over USB | Sjekk USB-forbindelse og kompatibel firmware. Vent etter omstart og koble til på nytt. |
| Ingen serielle meldinger | Sjekk riktig COM-port og loggvisning. Firmwaren må sende meldinger på 115200 baud. |
| Ingen bibliotekutgivelser | Sjekk GitHub Releases, internett og innstillingen for forhåndsutgivelser. |
| Wheel kan ikke installeres | Sjekk faktisk filsti, Python-versjon og arkitektur. Bruk pip via riktig Python-miljø. |

### Teknisk kontroll av nettverksoppdagelsen

For utviklere som har E-Link 0.3.1 installert i sitt Python-miljø:

```powershell
python -c "from elink import discover_peers; print(discover_peers(25001, 15))"
```

Kommandoen lytter passivt i 15 sekunder. Start mål-enhetene før testen. Det er ikke nødvendig å opprette en E-Link-ID eller en TCP-forbindelse til dem. Hvis den samme listen er ufullstendig utenfor Manager, undersøk nettverket og annonseringene først.

## 13. Sikkerhet og avgrensninger

- Bruk Manager og E-Link på et kontrollert lokalnett. Unngå å eksponere enhetens HTTP-grensesnitt eller E-Link-porter direkte mot internett.
- Aktiver administratorpassord der firmwaren støtter det. Vanlig HTTP og USB-forbindelsen er ikke i seg selv kryptert.
- Sjekk alltid hvilken enhet du endrer eller flasher. Test fysiske utganger med tilkoblet utstyr i sikker tilstand.
- Ny firmware, oppdateringer av Manager og bibliotekversjonen som er installert i utviklingsmiljøer er separate ting.
- Manuell flashing skjer over USB; Manager er ikke dokumentert her som et system for trådløs firmwareoppdatering, fjernstyring over internett eller full TCP-topologikartlegging.

## Prosjektreferanser

- [E-Link-firmware og utgivelser](https://github.com/XxD4rkNoahtorious666xX/Elektra-Link-Firmware)
- [E-Link-bibliotek og utgivelser](https://github.com/XxD4rkNoahtorious666xX/ELink-library/releases)
- [Elektra Launcher](https://github.com/XxD4rkNoahtorious666xX/ElektraLauncher)

*Dokumentasjonen er basert på tilgjengelig Manager-kildekode med USB-web, biblioteksiden og passiv E-Link-oppdagelse (bibliotek 0.3.1), med søkeport 25001. Menyer og firmwarefunksjoner kan variere mellom utgivelser.*
