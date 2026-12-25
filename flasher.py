"""Backend uten GUI. Esptool 4.x kjører isolert i en underprosess."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import hashlib
from contextlib import redirect_stdout, redirect_stderr
import json
import re
import subprocess
import sys
import tempfile
import time
from urllib.parse import quote, urlparse
from urllib.request import urlopen, Request

CHIPS = ("auto", "esp32", "esp32s2", "esp32s3", "esp32c2", "esp32c3", "esp32c6", "esp32h2", "esp32p4")
BAUDS = (115200, 230400, 460800, 921600)
MAX_BIN = 64 * 1024 * 1024
MAX_MANIFEST = 1024 * 1024
HASH_RE = re.compile(r"[a-fA-F0-9]{64}")
REPO_RE = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
SAFE_SEGMENT = re.compile(r"[A-Za-z0-9_.+-]+")

@dataclass(frozen=True)
class Part:
    offset: int
    path: Path
    sha256: str = ""

def parse_offset(value):
    s = str(value).strip()
    n = int(s, 16 if s.lower().startswith("0x") else 10)
    if n < 0 or n >= MAX_BIN or n % 4096:
        raise ValueError("Adressen må være mellom 0x0 og 0x3FFF000, justert til 0x1000.")
    return n

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def validate_parts(parts):
    if not parts:
        raise ValueError("Velg minst én BIN-fil.")
    end = 0
    for p in sorted(parts, key=lambda p: p.offset):
        parse_offset(p.offset)
        if not p.path.is_file() or p.path.suffix.lower() != ".bin":
            raise ValueError(f"Ugyldig BIN-fil: {p.path}")
        size = p.path.stat().st_size
        if not 0 < size <= MAX_BIN or p.offset + size > MAX_BIN:
            raise ValueError(f"Ugyldig filstørrelse: {p.path.name}")
        if p.offset < end:
            raise ValueError("BIN-filene overlapper i flashminnet.")
        end = (p.offset + size + 4095) // 4096 * 4096

def secure_open(url):
    if urlparse(url).scheme != "https":
        raise ValueError("Kun HTTPS-adresser er tillatt.")
    response = urlopen(Request(url, headers={"User-Agent": "ElektraFirmwareFlasher/1.0"}), timeout=25)
    if urlparse(response.geturl()).scheme != "https":
        response.close()
        raise ValueError("Nedlasting ble omdirigert til en usikker adresse.")
    return response

def load_manifest(source):
    if source.lower().startswith("https://"):
        with secure_open(source) as f:
            raw = f.read(MAX_MANIFEST + 1)
    else:
        with open(source, "rb") as f:
            raw = f.read(MAX_MANIFEST + 1)
    if len(raw) > MAX_MANIFEST:
        raise ValueError("Firmwarekatalogen er for stor.")
    obj = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(obj, dict) or obj.get("schema") != 1:
        raise ValueError("Firmwarekatalogen må ha schema 1.")
    repo = obj.get("repo", "")
    if not isinstance(repo, str) or not REPO_RE.fullmatch(repo) or any(x in (".", "..") for x in repo.split("/")):
        raise ValueError("Ugyldig GitHub-repo (eier/repo).")
    entries = obj.get("firmware")
    if not isinstance(entries, list):
        raise ValueError("Katalogen mangler firmware-listen.")
    result = []
    for e in entries:
        if e.get("enabled", True) is not True:
            continue
        for k in ("id", "name", "version", "tag"):
            if not isinstance(e.get(k), str) or not e[k].strip():
                raise ValueError(f"Mangler {k} i firmwarekatalogen.")
        chip = e.get("chip")
        if chip not in CHIPS[1:]:
            raise ValueError(f"Ugyldig brikketype: {chip}")
        tag = e["tag"]
        if not SAFE_SEGMENT.fullmatch(tag) or tag in (".", ".."):
            raise ValueError("Ugyldig release-tag.")
        baud = int(e.get("baud", 460800))
        if baud not in BAUDS:
            raise ValueError("Ugyldig baudrate.")
        files = e.get("files", [dict(asset=e.get("asset"), offset=e.get("offset"), sha256=e.get("sha256"))])
        if not isinstance(files, list) or not files or len(files) > 16:
            raise ValueError("Katalogen må inneholde 1–16 BIN-filer per versjon.")
        normalized = []
        for f in files:
            asset = f.get("asset")
            digest = f.get("sha256")
            if not isinstance(asset, str) or not SAFE_SEGMENT.fullmatch(asset) or not asset.lower().endswith(".bin"):
                raise ValueError("Ugyldig release-filnavn.")
            if not isinstance(digest, str) or not HASH_RE.fullmatch(digest):
                raise ValueError(f"Mangler gyldig SHA256 for {asset}.")
            size = f.get("size")
            if size is not None and (type(size) is not int or not 0 < size <= MAX_BIN):
                raise ValueError(f"Ugyldig størrelse for {asset}.")
            normalized.append({"asset": asset, "offset": parse_offset(f["offset"]), "sha256": digest.lower(), "size": size})
        result.append(dict(e, repo=repo, chip=chip, baud=baud, files=normalized))
    return result

def download_release(entry, directory, log, progress):
    parts = []
    files = entry["files"]
    for i, f in enumerate(files):
        url = f'https://github.com/{entry["repo"]}/releases/download/{quote(entry["tag"], safe="")}/{quote(f["asset"], safe="")}'
        dest = Path(directory) / f'{i}_{f["asset"]}'
        log(f'Laster ned {f["asset"]} …')
        h = hashlib.sha256()
        count = 0
        with secure_open(url) as r, dest.open("wb") as out:
            total = int(r.headers.get("Content-Length") or 0)
            if total > MAX_BIN:
                raise ValueError("Firmwarefilen er for stor.")
            for chunk in iter(lambda: r.read(65536), b""):
                count += len(chunk)
                if count > MAX_BIN:
                    raise ValueError("Firmwarefilen er for stor.")
                h.update(chunk)
                out.write(chunk)
                if total:
                    progress(100 * (i + min(1, count / total)) / len(files))
        if f.get("size") is not None and count != f["size"]:
            raise ValueError(f'Filstørrelsen stemmer ikke for {f["asset"]}. Ingen flashing utført.')
        if not count or h.hexdigest() != f["sha256"]:
            raise ValueError(f'SHA256 stemmer ikke for {f["asset"]}. Ingen flashing utført.')
        log(f'SHA256 OK: {f["asset"]}')
        parts.append(Part(f["offset"], dest, f["sha256"]))
        progress(100 * (i + 1) / len(files))
    validate_parts(parts)
    return parts

def base_args(port, chip, baud):
    if not port or chip not in CHIPS or baud not in BAUDS:
        raise ValueError("Velg port, brikketype og gyldig baudrate.")
    return ["--chip", chip, "--port", port, "--baud", str(baud)]

def flash_args(port, chip, baud, parts, erase=False):
    validate_parts(parts)
    args = base_args(port, chip, baud) + ["write_flash"]
    if erase:
        args += ["--erase-all"]
    for p in sorted(parts, key=lambda p: p.offset):
        args += [hex(p.offset), str(p.path.resolve())]
    return args

def worker_main(argv):
    log_path, *args = argv
    with open(log_path, "w", encoding="utf-8", buffering=1) as f, redirect_stdout(f), redirect_stderr(f):
        try:
            import esptool
            esptool.main(args)
            return 0
        except SystemExit as e:
            return e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
        except Exception as e:
            print(f"FEIL: {e}", flush=True)
            return 1

def run_esptool(args, log, progress):
    # Loggfil brukes også i en --windowed PyInstaller-build, der stdout kan være None.
    with tempfile.TemporaryDirectory(prefix="elektra_flash_") as tmp:
        path = Path(tmp) / "esptool.log"
        path.touch()
        cmd = [sys.executable]
        if not getattr(sys, "frozen", False):
            cmd += [str(Path(__file__).with_name("main.py").resolve())]
        cmd += ["--esptool-worker", str(path), *args]
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, creationflags=flags)
        buffer = ""
        with path.open("r", encoding="utf-8", errors="replace", newline="") as inp:
            while True:
                buffer += inp.read()
                lines = re.split(r"[\r\n]+", buffer)
                buffer = lines.pop()
                for line in lines:
                    if line:
                        log(line)
                        m = re.search(r"\(\s*(\d+)\s*%\)", line)
                        if m:
                            progress(min(99, int(m.group(1))))
                if proc.poll() is not None:
                    buffer += inp.read()
                    if buffer.strip():
                        log(buffer.strip())
                    break
                time.sleep(0.12)
        if proc.returncode:
            raise RuntimeError("esptool mislyktes. Se loggen. Prøv 115200 baud og BOOT/EN ved tilkoblingsfeil.")
        progress(100)
