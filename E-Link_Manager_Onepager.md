# E-Link Manager
**Installer, konfigurer og finn E-Link-enheter fra ett Windows-program.**

E-Link Manager er administrasjonsverktøyet for E-Link-systemet i Elektra. Det gjør det enkelt å klargjøre ESP32-enheter, endre innstillinger, finne aktive E-Link-enheter og feilsøke – uten å måtte programmere ESP32 selv.

## Hva kan du gjøre?

| Funksjon | Bruksområde |
|---|---|
| **Installasjon** | Installer nyeste kompatible E-Link-firmware fra GitHub på en ESP32 via USB. |
| **USB-konfigurasjon** | Still inn Wi-Fi, navn, E-Link-ID og enhetsfunksjoner uten fungerende Wi-Fi. Krever kompatibel firmware. |
| **Nettverk** | Finn ESP32-er, EKS Server, Client og andre kompatible E-Link-programmer. |
| **Webgrensesnitt** | Åpne og endre enhetens innstillinger over USB eller lokalnett. |
| **Biblioteker** | Last ned Python-wheels og C++-kildepakker til egne prosjekter. |
| **Seriell monitor** | Les oppstartslogg, meldinger og feil fra USB-enheten. |
| **Avansert** | Velg firmwareversjon, lokale BIN-filer og flashadresser. |

## Slik kommer du i gang

1. **Installer:** Koble ESP32 til USB, velg COM-port og trykk **Download** under Installasjon.
2. **Konfigurer:** Åpne USB-konfigurasjon, trykk **Koble til**, og angi Wi-Fi, E-Link-ID og øvrige innstillinger.
3. **Oppdag:** Åpne Nettverk, sjekk UDP-søkeport **25001**, og trykk **Oppdater**.
4. **Administrer:** Velg enheten og åpne webgrensesnittet hvis den tilbyr det. Bruk Seriell monitor ved behov.

## Manageren er ikke en sentral server

    ESP32 med knapp ←── E-Link / TCP ──→ EKS Server
           │                                  │
           └──────── UDP-annonseringer ───────┘
                             ↓
                     E-Link Manager

Nettverkssiden lytter passivt etter E-Link-annonseringer. Enhetene trenger **ikke** være koblet til Manageren for å vises. De må sende kompatible annonseringer på samme søkeport innenfor et tilgjengelig lokalnett.

## Greit å vite

- Koble fra USB-monitoren før flashing. Eksisterende enhetsinnstillinger kan bli overskrevet.
- Nedlasting av bibliotek installerer det ikke automatisk i andre programmer.
- Manageren kan lukkes når enhetene er konfigurert. Direkte E-Link-kommunikasjon fortsetter uavhengig av Manageren.

**Mer informasjon:** [E-Link-firmware](https://github.com/XxD4rkNoahtorious666xX/Elektra-Link-Firmware) · [E-Link-bibliotek](https://github.com/XxD4rkNoahtorious666xX/ELink-library/releases)

*Elektra · Funksjonsoversikt basert på Manager med E-Link-bibliotek 0.3.1.*
