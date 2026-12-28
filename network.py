"""Discover native E-Link peers using the library, plus legacy mDNS devices."""
from dataclasses import dataclass, replace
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
    elink_id: str = ""
    web_available: bool = True
    connect_port: int = 0

    @property
    def key(self):
        return (self.ip, self.elink_id, self.connect_port)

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
        # Firmware 0.2 used serverIp; 0.3 uses native E-Link identity;
        # 0.4 replaces the single destination with a targets list.
        if not isinstance(data, dict) or not all(k in data for k in
                ("version", "chip", "hostname", "name", "apName", "inputs", "adminEnabled")):
            return None
        if not isinstance(data["inputs"], list):
            return None
        legacy = isinstance(data.get("serverIp"), str)
        native = isinstance(data.get("elinkId"), str) and type(data.get("searchPort")) is int
        if not (legacy or native):
            return None
        if data.get("chip") not in ("ESP32","ESP32-S3","ESP32-C3"):
            return None
        if not all(isinstance(data.get(k),str) for k in ("name","hostname","version","chip")):
            return None
        return Device(data["name"],data["hostname"],ip,data["chip"],data["version"],
                      elink_id=data.get("elinkId", "") if native else "")
    except HTTPError as e:
        realm=e.headers.get("WWW-Authenticate","").lower()
        if e.code==401 and "e-link" in realm:
            a=advertised or {}
            return Device(a.get("name") or a.get("host") or ip,a.get("host",""),ip,
                          a.get("chip",""),a.get("version",""),"Passordbeskyttet")
    except (URLError,OSError,ValueError):
        pass
    return None

def discover_mdns(duration=3.0):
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


@dataclass
class ScanResult:
    devices: list[Device]
    warnings: list[str]


def discover(search_port=25001, duration=6.0):
    """Use the actual E-Link library for UDP discovery, enrich via HTTP.

    mDNS is a compatibility fallback for devices without broadcasts.
    This function is called in the Manager's background worker.
    """
    from elink import discover_peers
    warnings = []
    with ThreadPoolExecutor(max_workers=2) as workers:
        native_job = workers.submit(discover_peers, search_port, duration)
        mdns_job = workers.submit(discover_mdns)
        try:
            peers = native_job.result()
        except OSError as exc:
            peers = []
            warnings.append(f"E-Link UDP {search_port}: {exc}")
        try:
            mdns = mdns_job.result()
        except Exception as exc:
            mdns = []
            warnings.append(f"mDNS: {exc}")

    # Match HTTP details to the same ID when known; never assign a different
    # discovered peer the web interface of an unrelated ESP on the same IP.
    mdns_by_ip = {d.ip: d for d in mdns}
    ips = {p.ip for p in peers}
    def probe(ip):
        try:
            return ip, get_status(ip)
        except ValueError:
            return ip, None
    with ThreadPoolExecutor(max_workers=16) as pool:
        http = dict(pool.map(probe, ips))
    used = set()
    devices = []
    for peer in peers:
        d = http.get(peer.ip) or mdns_by_ip.get(peer.ip)
        # Protected HTTP devices don't expose their ID. Avoid assigning
        # an ambiguous address to multiple E-Link peers.
        same_ip_count = sum(p.ip == peer.ip for p in peers)
        matched = d and (d.elink_id == peer.elink_id or (not d.elink_id and same_ip_count == 1))
        if matched:
            devices.append(replace(d, elink_id=peer.elink_id, connect_port=peer.connect_port))
            used.add(peer.ip)
        else:
            devices.append(Device(peer.elink_id, "", peer.ip, state="E-Link oppdaget",
                                  elink_id=peer.elink_id, web_available=False,
                                  connect_port=peer.connect_port))
    for ip, d in mdns_by_ip.items():
        if ip not in used:
            devices.append(d)
    return ScanResult(sorted(devices, key=lambda d: (d.name.casefold(), d.ip, d.elink_id)), warnings)
