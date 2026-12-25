"""Apply only known additions to the user's current E-Link project."""
from pathlib import Path
import argparse
import shutil

def patch_text(text):
    additions = [
        ('MDNS.addService("http","tcp",80);', '''MDNS.addService("http","tcp",80);
            MDNS.addService("elink","tcp",80);
            MDNS.addServiceTxt("elink","tcp","name",cfg.name.c_str());
            MDNS.addServiceTxt("elink","tcp","version",VERSION);
            MDNS.addServiceTxt("elink","tcp","chip",CHIP);'''),
        ("void setup() {", '#include "elink_usb.h"\n\nvoid setup() {'),
        ("void loop() {", "void loop() {\n    pollUsbConfig();"),
    ]
    for before, after in additions:
        if after in text:
            continue
        if text.count(before) != 1:
            raise ValueError(f"Fant ikke entydig kodeanker: {before}. Ingen filer endret.")
        text = text.replace(before, after, 1)
    return text

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    args = parser.parse_args()
    root = args.project.resolve()
    source = root / "src/main.cpp"
    header = root / "include/elink_usb.h"
    original = source.read_text(encoding="utf-8-sig")
    required = ("encodeSettings(", "parseSettings(", "saveConfig(", "scheduleRestart(", "momentaryActive", "mdnsActive", "MAX_CONFIG", "CHIP")
    if any(x not in original for x in required):
        raise SystemExit("Dette firmwareprosjektet har en annen struktur. Ingen filer er endret.")
    modified = patch_text(original)
    payload = Path(__file__).with_name("elink_usb.h").read_bytes()
    if header.exists() and header.read_bytes() != payload:
        raise SystemExit("include/elink_usb.h finnes allerede med annet innhold. Ingen filer endret.")
    if modified == original and header.exists():
        print("USB-tillegg allerede installert.")
        return
    backup = source.with_suffix(".cpp.pre-usb.bak")
    if modified != original and backup.exists():
        raise SystemExit(f"Backup finnes allerede: {backup}. Ingen filer endret.")
    if modified != original:
        shutil.copy2(source, backup)
    if not header.exists():
        header.write_bytes(payload)
    source.write_text(modified, encoding="utf-8")
    print("USB-protokoll og E-Link-mDNS installert. Bygg og test firmware før publisering.")

if __name__ == "__main__":
    main()
