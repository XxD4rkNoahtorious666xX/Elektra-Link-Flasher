import io
import json
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
import usb_protocol as u
import network
from firmware_patch.legacy_patch import patch_text

class FakeSerial:
    def __init__(self, reply=None):
        self.data=bytearray();self.written=[];self.reply=reply
    @property
    def in_waiting(self):return len(self.data)
    def write(self,packet):
        self.written.append(packet)
        obj=json.loads(packet[len(u.PREFIX):])
        response={"id":obj["id"],"ok":True,"product":"E-Link","protocol":1}
        if self.reply:response.update(self.reply)
        self.data.extend(b"boot log\n"+u.PREFIX+b'{"id":"wrong","ok":true}\n'+u.PREFIX+json.dumps(response).encode()+b"\n")
        return len(packet)
    def read(self,n):
        result=bytes(self.data[:n]);del self.data[:n];return result
    def flush(self):pass

class USBTests(unittest.TestCase):
    def test_hello_and_wrong_nonce(self):
        fake=FakeSerial();s=u.UsbSession(fake)
        self.assertEqual(s.hello()["protocol"],1)
        self.assertEqual(s.last_log,["boot log"])
    def test_request_secret_not_logged(self):
        fake=FakeSerial({"config":{"name":"Test"}});s=u.UsbSession(fake)
        reply=s.request("get","my-secret")
        self.assertEqual(reply["config"]["name"],"Test")
        self.assertNotIn("my-secret",str(s.last_log))
        self.assertIn(b"my-secret",fake.written[0])
    def test_reject(self):
        s=u.UsbSession(FakeSerial({"ok":False,"error":"Invalid admin"}))
        with self.assertRaisesRegex(RuntimeError,"Invalid admin"):s.request("set")
    def test_split_line(self):
        s=u.UsbSession(FakeSerial())
        self.assertEqual(list(s.lines(b"abc")),[])
        self.assertEqual(list(s.lines(b"def\r\n")), [b"abcdef"])
        self.assertEqual(list(s.lines(b"x"*(u.MAX_LINE+1)+b"\nok\n")),[b"ok"])

class NetworkTests(unittest.TestCase):
    def test_status(self):
        d={"version":"0.2.0","chip":"ESP32","name":"Bar","hostname":"bar","apName":"E-Link","serverIp":"","inputs":[],"adminEnabled":False}
        with patch("network.build_opener") as op:
            op.return_value.open.return_value.__enter__.return_value.read.return_value=json.dumps(d).encode()
            found=network.get_status("192.168.1.22")
            self.assertEqual((found.name,found.ip),("Bar","192.168.1.22"))
            op.return_value.open.return_value.__enter__.return_value.read.return_value=b'{"name":"Printer"}'
            self.assertIsNone(network.get_status("192.168.1.22"))
    def test_firmware_04(self):
        d={"version":"0.4.0","chip":"ESP32","name":"Bar","hostname":"bar","apName":"E-Link",
           "elinkId":"ESP-Bar","searchPort":25001,"targets":[],"inputs":[],"adminEnabled":False}
        with patch("network.build_opener") as op:
            op.return_value.open.return_value.__enter__.return_value.read.return_value=json.dumps(d).encode()
            found=network.get_status("192.168.1.22")
            self.assertEqual((found.name,found.version),("Bar","0.4.0"))
            del d["elinkId"]
            op.return_value.open.return_value.__enter__.return_value.read.return_value=json.dumps(d).encode()
            self.assertIsNone(network.get_status("192.168.1.22"))
    def test_protected(self):
        with patch("network.build_opener") as op:
            op.return_value.open.side_effect=HTTPError("http://192.168.1.3",401,"Unauthorized",{"WWW-Authenticate":'Basic realm="E-Link"'},None)
            found=network.get_status("192.168.1.3",{"name":"Desk","host":"desk"})
            self.assertEqual(found.name,"Desk")
            self.assertEqual(found.state,"Passordbeskyttet")

class PatchTests(unittest.TestCase):
    def test_idempotent(self):
        source='MDNS.addService("http","tcp",80);\nvoid setup() {\n}\nvoid loop() {\n}'
        result=patch_text(source)
        self.assertIn('MDNS.addService("elink","tcp",80);',result)
        self.assertIn('#include "elink_usb.h"',result)
        self.assertIn("pollUsbConfig();",result)
        self.assertEqual(patch_text(result),result)
    def test_missing_anchors(self):
        with self.assertRaises(ValueError):patch_text("void setup() {}")
