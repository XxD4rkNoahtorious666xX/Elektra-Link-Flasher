"""Automatisk valg av E-Link-utgave, basert på esptool-identifikasjon."""
import re
import tempfile
from urllib.error import HTTPError, URLError
import flasher as fw
from config import REPO, CATALOG_URL

ELINK_IDS = {
    "esp32": {"elink", "elink-esp32"},
    "esp32s3": {"elink", "elink-esp32-s3", "elink-esp32s3"},
    "esp32c3": {"elink", "elink-esp32-c3", "elink-esp32c3"},
}
DISPLAY = {"esp32": "ESP32", "esp32s3": "ESP32-S3", "esp32c3": "ESP32-C3"}

def identify_chip(lines):
    # Prefer esptool's canonical autodetection result; fall back to chip descriptions.
    text = "\n".join(lines)
    canonical = re.findall(r"Detecting chip type\s*\.*\s*(ESP32(?:-[A-Za-z0-9]+)?)\b", text, re.I)
    if canonical:
        name = canonical[-1].lower()
        mapping = {"esp32":"esp32", "esp32-s3":"esp32s3", "esp32-c3":"esp32c3"}
        if name in mapping:
            return mapping[name]
        raise ValueError(f"{name.upper()} støttes ikke av enkel E-Link-installasjon.")
    match = re.search(r"Chip is\s+(ESP32(?:-[A-Za-z0-9]+)?)\b", text, re.I)
    if match:
        name = match.group(1).upper()
        if name in ("ESP32-S3", "ESP32-C3"):
            return {"ESP32-S3":"esp32s3", "ESP32-C3":"esp32c3"}[name]
        if name == "ESP32" or re.fullmatch(r"ESP32-(D0WD[A-Z0-9]*|D0WDR2|S0WD[A-Z0-9]*|PICO|U4WDH)", name):
            return "esp32"
        raise ValueError(f"{name} støttes ikke av enkel E-Link-installasjon.")
    raise ValueError("Kunne ikke identifisere ESP32-typen. Se detaljloggen.")

def choose_release(entries, chip):
    if chip not in ELINK_IDS:
        raise ValueError("Brikketypen støttes ikke.")
    choices = []
    for entry in entries:
        if entry.get("enabled", True) is not True or entry.get("id") not in ELINK_IDS[chip] or entry.get("chip") != chip:
            continue
        if entry.get("repo", "").casefold() != REPO.casefold():
            raise ValueError("Firmwarekatalogen peker på feil repository.")
        version = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", entry["version"])
        if version:
            choices.append((tuple(map(int, version.groups())), entry))
    if not choices:
        raise ValueError(f"Ingen aktiv E-Link-versjon for {DISPLAY[chip]} i firmwarekatalogen.")
    choices.sort(key=lambda item: item[0], reverse=True)
    if len(choices) > 1 and choices[0][0] == choices[1][0]:
        raise ValueError("Flere like firmwareversjoner for samme brikke. Kontroller katalogen.")
    return choices[0][1]

def select_port(ports, selected=None):
    """Auto-select only an unambiguous port, never an arbitrary first port."""
    devices = {p.device for p in ports}
    if selected in devices:
        return selected
    usb = [p.device for p in ports if getattr(p, "vid", None) is not None or "USB" in getattr(p, "hwid", "").upper()]
    if len(usb) == 1:
        return usb[0]
    if len(devices) == 1:
        return next(iter(devices))
    return None

def install(port, log, progress, status, on_release, check_port):
    """Single-click install, does not erase all flash or force security options."""
    status("Identifiserer ESP32 …")
    progress(3)
    lines = []
    def capture(line):
        lines.append(line)
        log(line)
    fw.run_esptool(fw.base_args(port, "auto", 115200) + ["flash_id"], capture, lambda _: None)
    chip = identify_chip(lines)
    check_port()
    status("Henter nyeste E-Link fra GitHub …")
    progress(10)
    try:
        entries = fw.load_manifest(CATALOG_URL)
    except HTTPError as e:
        raise RuntimeError(f"GitHub-katalogen er utilgjengelig (HTTP {e.code}). Kontroller at firmware.json er publisert på main.") from e
    except URLError as e:
        raise RuntimeError(f"Kunne ikke kontakte GitHub: {e.reason}") from e
    entry = choose_release(entries, chip)
    on_release(chip, entry["version"])
    log(f'Valgt {entry["name"]} {entry["version"]} for {DISPLAY[chip]} ({entry["tag"]}).')
    with tempfile.TemporaryDirectory(prefix="elink_") as temp:
        status("Laster ned og verifiserer firmware …")
        progress(15)
        parts = fw.download_release(entry, temp, log, lambda p: progress(15 + p * 0.30))
        check_port()
        status("Installerer E-Link. Ikke koble fra USB …")
        progress(45)
        # Offset, chip, baud and hash all come from verified catalog.
        # esptool validates actual chip again during writing.
        fw.run_esptool(fw.flash_args(port, chip, entry["baud"], parts),
                       log, lambda p: progress(45 + p * 0.54))
    progress(100)
    return DISPLAY[chip], entry["version"]
