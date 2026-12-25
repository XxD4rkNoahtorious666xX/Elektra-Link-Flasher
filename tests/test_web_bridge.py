import base64
import gzip
import json
import unittest
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from pathlib import Path
from web_bridge import Bridge
from usb_protocol import UsbSession, PREFIX
from firmware_patch.apply_patch import patch_text

class SimulatedSerial:
    """Exercise the real USB framing + localhost HTTP server end to end."""
    def __init__(self):
        self.data=bytearray()
        self.config={"name":"E-Link test"}
        self.password=""
        self.rebooted=False
        self.requests=[]
        self.assets={"/":gzip.compress(b"<h1>E-Link</h1>"),
                     "/app.js":gzip.compress(bytes(range(256))*20),
                     "/style.css":gzip.compress(b"body{}")}
        # force several chunks (incompressible bytes, fixed predictable test)
        import random
        self.assets["/app.js"]=gzip.compress(random.Random(21).randbytes(3200))
    @property
    def in_waiting(self):return len(self.data)
    def read(self,n):
        result=bytes(self.data[:n]);del self.data[:n];return result
    def flush(self):pass
    def close(self):pass
    def write(self,packet):
        req=json.loads(packet[len(PREFIX):])
        self.requests.append(req)
        out={"id":req["id"],"ok":True}
        if req["op"]=="hello":
            out.update(product="E-Link",protocol=1,web=1)
        else:
            path=req["path"];method=req["method"]
            if self.password and req.get("admin")!=self.password:
                out.update(status=401,body={"error":"Admin"})
            elif path in self.assets:
                asset=self.assets[path];offset=req["offset"]
                out.update(status=200,offset=offset,total=len(asset),hex=asset[offset:offset+1024].hex())
            elif path=="/api/config" and method=="GET":
                out.update(status=200,body=self.config)
            elif path=="/api/config" and method=="POST":
                assert req["write"]==1
                self.config=req["body"]
                out.update(status=200,body={"ok":True,"restart":False})
            elif path=="/api/status":
                out.update(status=200,body={"name":self.config["name"],"connected":False})
            elif path=="/api/reboot":
                self.rebooted=True;out.update(status=200,body={"ok":True})
            elif path=="/api/test":
                out.update(status=503,body={"error":"WiFi frakoblet."})
            else:
                raise AssertionError(req)
        self.data.extend(b"boot log\n"+PREFIX+json.dumps(out).encode()+b"\n")
        return len(packet)

class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.fake=SimulatedSerial()
        self.session=UsbSession(self.fake)
        self.bridge=Bridge(self.session)
    def tearDown(self):
        self.bridge.close()
        self.session.close()
    def get(self,path,headers=None):
        return urlopen(Request(self.bridge.url+path,headers=headers or {}),timeout=8)
    def post(self,path,data,headers=None):
        return urlopen(Request(self.bridge.url+path,data=json.dumps(data).encode(),
                        headers={"Content-Type":"application/json",**(headers or {})}),timeout=8)
    def test_assets_from_device_with_chunks(self):
        for path,asset in self.fake.assets.items():
            with self.get(path) as r:
                self.assertEqual(r.headers["Content-Encoding"],"gzip")
                self.assertEqual(r.read(),asset)
        self.assertGreater(len([r for r in self.fake.requests if r["path"]=="/app.js"]),2)
        self.assertIn("boot log",self.session.last_log)
    def test_config_read_write_and_status(self):
        with self.get("/api/config") as r:
            self.assertEqual(json.load(r)["name"],"E-Link test")
        with self.post("/api/config",{"name":"Ny enhet"},{"X-ELink":"1"}) as r:
            self.assertTrue(json.load(r)["ok"])
        with self.get("/api/status") as r:
            self.assertEqual(json.load(r),{"name":"Ny enhet","connected":False})
        with self.post("/api/reboot",{},{"X-ELink":"1"}):
            self.assertTrue(self.fake.rebooted)
    def test_auth_and_error_code(self):
        self.fake.password="hemmelig"
        with self.assertRaises(HTTPError) as e:self.get("/")
        self.assertEqual(e.exception.code,401)
        self.assertIn("E-Link",e.exception.headers["WWW-Authenticate"])
        auth="Basic "+base64.b64encode(b"admin:hemmelig").decode()
        with self.get("/",{"Authorization":auth}) as r:
            self.assertEqual(r.status,200)
        with self.assertRaises(HTTPError) as e:
            self.post("/api/test",{},{"X-ELink":"1","Authorization":auth})
        self.assertEqual(e.exception.code,503)
    def test_reject_cross_origin_and_unintended_writes(self):
        for headers in ({"Host":"evil.invalid"},{"Origin":"http://evil.invalid"},{"Sec-Fetch-Site":"cross-site"}):
            with self.assertRaises(HTTPError) as e:self.get("/",headers)
            self.assertEqual(e.exception.code,403)
        with self.assertRaises(HTTPError) as e:self.post("/api/reboot",{})
        self.assertEqual(e.exception.code,403)
        self.assertEqual(self.fake.requests,[])
    def test_unsupported_endpoint(self):
        with self.assertRaises(HTTPError) as e:self.get("/other")
        self.assertEqual(e.exception.code,404)
        self.assertEqual(self.fake.requests,[])

class FirmwarePatchTests(unittest.TestCase):
    def test_anchors(self):
        source='''MDNS.addService("http","tcp",80);
bool authorized(bool write=false) {
void replyJson(int code,const JsonDocument& d) {
bool body(JsonDocument& d) {
web.on("/api/config",HTTP_GET,
web.on("/api/config",HTTP_POST,
web.on("/api/status",HTTP_GET,
web.on("/api/test",HTTP_POST,
web.on("/api/reboot",HTTP_POST,
void setup() {
void loop() {'''
        patched=patch_text(source)
        self.assertEqual(patched.count("registerApi("),5)
        self.assertEqual(patched,patch_text(patched))
        with self.assertRaises(ValueError):patch_text(source.replace('HTTP_POST,','HTTP_PUT,'))
