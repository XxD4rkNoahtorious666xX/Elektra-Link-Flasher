"""Public GitHub Releases library downloads, no account/token required."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener
import hashlib
import json
import os
import re
import tempfile

REPO = "XxD4rkNoahtorious666xX/ELink-library"
RELEASES_URL = f"https://github.com/{REPO}/releases"
MAX_DOWNLOAD = 512 * 1024 * 1024
MAX_JSON = 8 * 1024 * 1024
_HOSTS = {"github.com", "api.github.com", "codeload.github.com",
          "release-assets.githubusercontent.com", "objects.githubusercontent.com",
          "github-releases.githubusercontent.com"}

@dataclass(frozen=True)
class Asset:
    name: str
    url: str
    kind: str
    size: int | None = None
    digest: str | None = None

@dataclass(frozen=True)
class Release:
    tag: str
    title: str
    prerelease: bool
    assets: tuple[Asset, ...]

def _check_url(url):
    p = urlsplit(url)
    if p.scheme != "https" or p.hostname not in _HOSTS or p.port not in (None,443) or p.username or p.password:
        raise ValueError("Uventet adresse fra GitHub.")
    return url

class _GitHubRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def _open(url, accept="application/octet-stream"):
    _check_url(url)
    client = build_opener(_GitHubRedirect)
    return client.open(Request(url, headers={"User-Agent":"Elektra-ELink-Manager",
                                            "Accept":accept}), timeout=25)

def _safe_file(name):
    return (isinstance(name, str) and bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,199}", name))
            and not name.endswith(".") and name.split(".")[0].upper() not in
            {"CON","PRN","AUX","NUL",*(f"COM{i}" for i in range(1,10)),*(f"LPT{i}" for i in range(1,10))})

def parse_releases(rows):
    if not isinstance(rows, list):
        raise ValueError("GitHub svarte ikke med en release-liste.")
    releases = []
    for obj in rows:
        if not isinstance(obj, dict) or obj.get("draft"):
            continue
        tag = obj.get("tag_name")
        if not isinstance(tag,str) or not tag or len(tag)>200:
            continue
        items = []
        for a in obj.get("assets", []):
            if not isinstance(a,dict) or a.get("state","uploaded")!="uploaded":
                continue
            name = a.get("name")
            if not _safe_file(name):
                continue
            lower=name.lower()
            kind=("Python wheel" if lower.endswith(".whl") else
                  "ZIP / kildekode" if lower.endswith((".zip",".tar.gz",".tgz")) else
                  "Python kildepakke" if lower.endswith(".tar.bz2") else None)
            if kind is None:
                continue
            size=a.get("size")
            if type(size) is not int or not 0<size<=MAX_DOWNLOAD:
                continue
            digest=a.get("digest")
            sha=None
            if isinstance(digest,str) and re.fullmatch(r"sha256:[0-9a-fA-F]{64}",digest):
                sha=digest.split(":")[1].lower()
            # Build the expected download URL rather than trusting arbitrary response URLs.
            url=f"https://github.com/{REPO}/releases/download/{quote(tag,safe='')}/{quote(name,safe='')}"
            items.append(Asset(name,url,kind,size,sha))
        # Every published release has an archive of its tagged source tree.
        safe_tag=re.sub(r"[^A-Za-z0-9_.+-]","_",tag)[:100]
        source_name=f"ELink-library-{safe_tag}-source.zip"
        items.append(Asset(source_name,
                   f"https://api.github.com/repos/{REPO}/zipball/{quote(tag,safe='')}",
                   "Kildekode (Python/C++)"))
        title=obj.get("name") or tag
        releases.append(Release(tag,str(title),bool(obj.get("prerelease")),tuple(items)))
    return releases

def fetch_releases():
    items=[]
    for page in range(1,6):
        url=f"https://api.github.com/repos/{REPO}/releases?per_page=100&page={page}"
        try:
            with _open(url,"application/vnd.github+json") as response:
                raw=response.read(MAX_JSON+1)
        except HTTPError as exc:
            if exc.code==404:
                raise RuntimeError("Repositoryet er ikke offentlig tilgjengelig, eller adressen er feil.") from exc
            if exc.code in (403,429):
                raise RuntimeError("GitHub avviste forespørselen (mulig API-grense eller manglende tilgang). Prøv igjen senere.") from exc
            raise
        if len(raw)>MAX_JSON:
            raise ValueError("GitHub-listen er for stor.")
        rows=json.loads(raw)
        items.extend(parse_releases(rows))
        if len(rows)<100:
            break
    return items

def download_asset(asset, destination, on_progress=lambda current,total:None):
    """Save to a temporary file first; do not overwrite until fully validated."""
    destination=Path(destination)
    if not destination.parent.is_dir() or not _safe_file(destination.name):
        raise ValueError("Ugyldig filnavn eller mappe.")
    if Path(asset.name).suffix.lower()!=destination.suffix.lower():
        raise ValueError("Behold filendelsen til biblioteket.")
    file_path=None
    try:
        with tempfile.NamedTemporaryFile(dir=destination.parent,prefix=".elink-",suffix=".part",delete=False) as out:
            file_path=Path(out.name)
            with _open(asset.url) as response:
                content_type=response.headers.get("Content-Type","").lower()
                if "text/html" in content_type or "application/json" in content_type:
                    raise ValueError("GitHub returnerte en nettside eller feilmelding, ikke en bibliotekfil.")
                length=response.headers.get("Content-Length")
                announced=int(length) if length and length.isdigit() else None
                total=asset.size if asset.size is not None else announced
                if total is not None and not 0<total<=MAX_DOWNLOAD:
                    raise ValueError("Ugyldig filstørrelse.")
                if asset.size is not None and announced is not None and asset.size!=announced:
                    raise ValueError("Filstørrelse stemmer ikke med release.")
                count=0
                h=hashlib.sha256()
                while True:
                    chunk=response.read(256*1024)
                    if not chunk:break
                    count+=len(chunk)
                    if count>MAX_DOWNLOAD or (total is not None and count>total):
                        raise ValueError("Nedlastingen overskrider oppgitt størrelse.")
                    out.write(chunk);h.update(chunk);on_progress(count,total)
                if not count or (total is not None and count!=total):
                    raise ValueError("Nedlastingen er ufullstendig.")
                if asset.digest is not None and h.hexdigest()!=asset.digest:
                    raise ValueError("SHA-256 stemmer ikke. Filen ble ikke lagret.")
        os.replace(file_path,destination)
        file_path=None
        return destination,asset.digest is not None
    finally:
        if file_path is not None:
            file_path.unlink(missing_ok=True)
