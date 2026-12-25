import tempfile
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import simple_backend as sb
from config import REPO

def entry(chip, version, ident="elink", **kw):
    return dict(chip=chip, version=version, id=ident, repo=REPO, enabled=True,
                name="E-Link", baud=460800, tag="v"+version, files=[], **kw)

class SimpleTests(unittest.TestCase):
    def test_chips(self):
        for line, chip in [
            ("Detecting chip type... ESP32", "esp32"),
            ("Detecting chip type... ESP32-S3", "esp32s3"),
            ("Detecting chip type... ESP32-C3", "esp32c3"),
            ("Chip is ESP32-D0WDQ6 (revision v1.0)", "esp32"),
            ("Chip is ESP32-PICO-D4 (revision 1)", "esp32"),
            ("Chip is ESP32-S3 (QFN56) (revision v0.2)", "esp32s3"),
            ("Chip is ESP32-C3 (revision v0.3)", "esp32c3"),
        ]:
            self.assertEqual(sb.identify_chip([line]),chip)
        for line in ["Detecting chip type... ESP32-C6","Chip is ESP32-S2","No serial data received"]:
            with self.assertRaises(ValueError):
                sb.identify_chip([line])
    def test_selection(self):
        rows = [entry("esp32", "0.9.0"),entry("esp32", "0.10.0"),entry("esp32c3", "9.0.0", "elink-esp32-c3")]
        rows.append(dict(entry("esp32","9.0.0"), enabled=False))
        rows.append(dict(entry("esp32","10.0.0"),id="other"))
        self.assertEqual(sb.choose_release(rows,"esp32")["version"],"0.10.0")
        self.assertEqual(sb.choose_release(rows,"esp32c3")["version"],"9.0.0")
        with self.assertRaises(ValueError):
            sb.choose_release(rows, "esp32s3")
        with self.assertRaises(ValueError):
            sb.choose_release([dict(entry("esp32","2.0.0"),repo="other/repo")], "esp32")
    def test_port(self):
        a = SimpleNamespace(device="COM3", vid=1234, hwid="USB")
        b = SimpleNamespace(device="COM5", vid=1234, hwid="USB")
        c = SimpleNamespace(device="COM1", vid=None, hwid="Bluetooth")
        self.assertIsNone(sb.select_port([]))
        self.assertEqual(sb.select_port([a,c]),"COM3")
        self.assertIsNone(sb.select_port([a,b,c]))
        self.assertEqual(sb.select_port([a,b,c],"COM5"),"COM5")
    def test_one_click(self):
        row = entry("esp32s3", "1.0.0", "elink-esp32-s3")
        with patch("simple_backend.fw.run_esptool") as run, patch("simple_backend.fw.load_manifest",return_value=[row]), patch("simple_backend.fw.download_release",return_value=["mock"]) as dl, patch("simple_backend.fw.flash_args",return_value=["flash"]) as args:
            run.side_effect=lambda command, log, progress: log("Chip is ESP32-S3") if "flash_id" in command else None
            release=[]
            result=sb.install("COM3",lambda _:None,lambda _:None,lambda _:None,lambda c,v:release.append((c,v)),lambda:None)
            self.assertEqual(result,("ESP32-S3","1.0.0"))
            self.assertEqual(release,[("esp32s3","1.0.0")])
            self.assertEqual(dl.call_args.args[0],row)
            self.assertEqual(args.call_args.args[:3],("COM3","esp32s3",460800))
            self.assertEqual(run.call_count,2)
    def test_bad_download_never_flashes(self):
        row = entry("esp32","1.0.0")
        with patch("simple_backend.fw.run_esptool",side_effect=lambda command,log,progress:log("Chip is ESP32")) as run, patch("simple_backend.fw.load_manifest",return_value=[row]), patch("simple_backend.fw.download_release",side_effect=ValueError("SHA256 mismatch")):
            with self.assertRaises(ValueError):
                sb.install("COM3",lambda _:None,lambda _:None,lambda _:None,lambda *_:None,lambda:None)
            self.assertEqual(run.call_count,1)

if __name__ == "__main__":
    unittest.main()
