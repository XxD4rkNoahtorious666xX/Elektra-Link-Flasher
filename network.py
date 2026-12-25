"""Discover E-Link using mDNS and its existing read-only status endpoint."""
from dataclasses import dataclass
import ipaddress
import json
import time
import threading
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from urllib.error import HTTPError, URLError

@dataclass(frozen=True)
class Device:
    name: str
    hostname: str
    ip: str
    chip: str = ""
    version: str = ""
    state: str = "Online"

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def get_status(ip, advertised=None):
    address = ipaddress.IPv4Address(ip)
    if address.is_unspecified or address.is_multicast or address.is_loopback:
        raise ValueError("Ugyldig IPv4-adresse.")
    ip = str(address)
    opener = build_opener(ProxyHandler({}), NoRedirect())
    try:
        with opener.open(Request(f"http://{ip}/api/status", headers={"Accept":"application/json"}), timeout=1.5) as r:
            raw = r.read(65537)
            if len(raw)>65536:
                return None
            data=json.loads(raw)
        if not isinstance(data, dict) or not all(k in data for k in ("version","chip","hostname","name","apName","serverIp","inputs","adminEnabled")):
            return None
        if data.get("chip") not in ("ESP32","ESP32-S3","ESP32-C3"):
            return None
        if not all(isinstance(data.get(k),str) for k in ("name","hostname","version","chip")):
            return None
        return Device(data["name"],data["hostname"],ip,data["chip"],data["version"])
    except HTTPError as e:
        realm=e.headers.get("WWW-Authenticate","").lower()
        if e.code==401 and "e-link" in realm:
            a=advertised or {}
            return Device(a.get("name") or a.get("host") or ip,a.get("host",""),ip,
                          a.get("chip",""),a.get("version",""),"Passordbeskyttet")
    except (URLError,OSError,ValueError):
        pass
    return None

def discover(duration=3.0):
    from zeroconf import Zeroconf, ServiceBrowser, IPVersion
    found=set()
    lock=threading.Lock()
    class Listener:
        def add_service(self, zc, typ, name):
            with lock: found.add((typ,name))
        def update_service(self, zc, typ, name):
            self.add_service(zc,typ,name)
        def remove_service(self, zc, typ, name):
            with lock: found.discard((typ,name))
    zc=Zeroconf(ip_version=IPVersion.V4Only)
    browsers=[]
    try:
        listener=Listener()
        for service in ("_elink._tcp.local.","_http._tcp.local."):
            browsers.append(ServiceBrowser(zc,service,listener))
        time.sleep(duration)
        with lock: services=list(found)
        # Resolve a bounded number of services concurrently, preferring E-Link announcements.
        services.sort(key=lambda pair: pair[0]!="_elink._tcp.local.")
        def resolve(pair):
            typ,name=pair
            info=zc.get_service_info(typ,name,timeout=1200)
            if info is None or info.port!=80:
                return []
            props={k.decode("utf-8","replace"): (v or b"").decode("utf-8","replace")
                   for k,v in info.properties.items()}
            props["host"]=(info.server or name).removesuffix(".local.")
            if typ!="_elink._tcp.local.":
                props={ "host":props["host"] }
            return [(ip,props,typ=="_elink._tcp.local.") for ip in info.parsed_addresses(IPVersion.V4Only)]
        with ThreadPoolExecutor(max_workers=16) as pool:
            candidates={}
            for items in pool.map(resolve,services[:160]):
                for ip,props,dedicated in items:
                    if ip not in candidates or dedicated:
                        candidates[ip]=(ip,props)
            def probe(item):
                ip,props=item
                try: return get_status(ip,props)
                except ValueError: return None
            devices=[d for d in pool.map(probe,candidates.values()) if d]
        return sorted(devices,key=lambda d:(d.name.casefold(),d.ip))
    finally:
        for browser in browsers:
            browser.cancel()
        zc.close()
