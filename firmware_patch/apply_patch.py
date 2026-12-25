"""Install E-Link USB web support, preserving current release automation and source."""
from pathlib import Path
import argparse
import shutil
try:
    from .legacy_patch import patch_text as legacy_patch
except ImportError:
    from legacy_patch import patch_text as legacy_patch

def replace_once(text, before, after):
    if after in text:
        return text
    if text.count(before) != 1:
        raise ValueError("Fant ikke entydig kodeanker: "+before[:100])
    return text.replace(before, after, 1)

def patch_text(text):
    text = legacy_patch(text)
    replacements = [
        ('bool authorized(bool write=false) {',
         '#include "elink_web_transport.h"\n\nbool authorized(bool write=false) {\n    if(usbWebContext) return true;'),
        ('void replyJson(int code,const JsonDocument& d) {',
         'void replyJson(int code,const JsonDocument& d) {\n    if(usbWebContext) {\n        usbWebContext->reply["status"]=code;\n        usbWebContext->reply["body"]=d.as<JsonVariantConst>();\n        return;\n    }'),
        ('bool body(JsonDocument& d) {',
         'bool body(JsonDocument& d) {\n    if(usbWebContext) {\n        auto data=usbWebContext->body;\n        if(data.isNull() || measureJson(data)>MAX_CONFIG+1024) {errorJson(413,"Ugyldig størrelse på forespørsel.");return false;}\n        d.set(data);\n        if(d.overflowed()) {errorJson(507,"For lite minne.");return false;}\n        return true;\n    }'),
    ]
    for path,method in [("/api/config","HTTP_GET"),("/api/config","HTTP_POST"),("/api/status","HTTP_GET"),("/api/test","HTTP_POST"),("/api/reboot","HTTP_POST")]:
        before=f'web.on("{path}",{method},'
        replacements.append((before,f'registerApi("{path}",{method},'))
    for before,after in replacements:
        text=replace_once(text,before,after)
    return text

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project",type=Path)
    args=parser.parse_args()
    root=args.project.resolve()
    source=root/"src/main.cpp"
    original=source.read_text(encoding="utf-8-sig")
    try:
        modified=patch_text(original)
    except ValueError as e:
        raise SystemExit(str(e)+". Ingen filer endret.")
    here=Path(__file__).parent
    payloads={name:(here/name).read_bytes() for name in ("elink_usb.h","elink_web_transport.h")}
    for name,data in payloads.items():
        target=root/"include"/name
        if target.exists() and target.read_bytes()!=data:
            if name!="elink_usb.h" or target.read_bytes().replace(b"\r\n",b"\n")!=(here/"elink_usb_v1.h").read_bytes().replace(b"\r\n",b"\n"):
                raise SystemExit(f"{target} har ukjent innhold. Ingen filer endret.")
    changes={source:modified.encode("utf-8")} if modified!=original else {}
    for name,data in payloads.items():
        target=root/"include"/name
        if not target.exists() or target.read_bytes()!=data:changes[target]=data
    if not changes:
        print("USB-webstøtte er allerede installert.")
        return
    backup=root/".elink-webusb-backup"
    if backup.exists():
        raise SystemExit(f"Backup finnes allerede: {backup}. Ingen filer endret.")
    backup.mkdir()
    for target in changes:
        if target.exists():
            original_path=backup/target.relative_to(root)
            original_path.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(target,original_path)
    for target,data in changes.items():target.write_bytes(data)
    print("USB-webstøtte installert. Backup:",backup)
    print("Bygg og test med pio run -e esp32 -t upload")
if __name__=="__main__":main()
