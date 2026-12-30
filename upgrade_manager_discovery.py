"""Update only the Manager's E-Link dependency and default discovery port."""
from pathlib import Path
import argparse
import re
import ast
import shutil

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("manager_dir",type=Path)
    root=parser.parse_args().manager_dir.resolve()
    req, main, network=(root/n for n in ("requirements.txt","main.py","network.py"))
    if not all(p.is_file() for p in (req,main,network)):
        raise SystemExit("Velg Manager-prosjektmappen med requirements.txt, main.py og network.py.")
    requirements=req.read_text(encoding="utf-8-sig")
    ui=main.read_text(encoding="utf-8-sig")
    discovery=network.read_text(encoding="utf-8-sig")
    if "from elink import discover_peers" not in discovery:
        raise SystemExit("Manager har en annen nettverksimplementasjon. Send network.py; ingen endring gjort.")
    # Replace the old vendored wheel or old package requirement, not other packages.
    lines=[]
    new_requirement="elektra-elink>=0.3.1,<0.4"
    seen=False
    for line in requirements.splitlines():
        stripped=line.strip()
        if not stripped.startswith("#") and re.search(r"(?i)(?:^|[/\\])elektra[-_]elink(?=[\s<>=!~;@\[\-]|$)",stripped):
            if not seen:
                lines.append(new_requirement)
                seen=True
        else:
            lines.append(line)
    if not seen:
        lines.append(new_requirement)
    changes={req:"\n".join(lines)+"\n",
             main:ui.replace('"searchPort",15001,type=int','"searchPort",25001,type=int'),
             network:discovery.replace("def discover(search_port=15001,","def discover(search_port=25001,")}
    for file in (main,network):
        ast.parse(changes[file])
    for file,updated in changes.items():
        if file.read_text(encoding="utf-8-sig")==updated: continue
        backup=file.with_name(file.name+".discovery.bak")
        if not backup.exists(): shutil.copy2(file,backup)
        file.write_text(updated,encoding="utf-8")
        print("Oppdatert:",file.name)
    print("Installer den nye Windows-wheel i Managers .venv FØR build.bat.")
    print("Standard søkeport i Manager: 25001. Eksisterende lagret søkeport beholdes.")

if __name__=="__main__": main()
