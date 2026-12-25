import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import hashlib
import flasher as f

class Response(io.BytesIO):
    def __init__(self, data):
        super().__init__(data)
        self.headers = {"Content-Length": str(len(data))}

class BackendTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.bin = self.root / "firmware.bin"
        self.bin.write_bytes(b"abc" * 1500)
        self.digest = hashlib.sha256(self.bin.read_bytes()).hexdigest()
        self.manifest = self.root / "catalog.json"
        self.entry = dict(id="test", name="Test", version="1.0", chip="esp32", tag="test-v1",
                          asset="firmware.bin", sha256=self.digest, offset="0x10000")
    def write_manifest(self, entry):
        self.manifest.write_text(json.dumps({"schema": 1, "repo": "test/repo", "firmware":[entry]}))
        return f.load_manifest(str(self.manifest))
    def test_offsets(self):
        self.assertEqual(f.parse_offset("0x10000"), 65536)
        self.assertEqual(f.parse_offset("65536"), 65536)
        for bad in ("0x1", "-4096", "not hex", "0x4000000"):
            with self.assertRaises(ValueError):
                f.parse_offset(bad)
    def test_hash(self):
        self.assertEqual(f.sha256_file(self.bin), self.digest)
    def test_args(self):
        args = f.flash_args("COM4", "esp32", 460800, [f.Part(65536, self.bin)])
        self.assertEqual(args[:7], ["--chip","esp32","--port","COM4","--baud","460800","write_flash"])
        self.assertEqual(args[-2], "0x10000")
        # Windows may return a different spelling of the same absolute path
        # (e.g. a short temporary-directory name). Compare normalized paths.
        self.assertEqual(Path(args[-1]).resolve(), self.bin.resolve())
        self.assertNotIn("--erase-all", args)
        self.assertIn("--erase-all", f.flash_args("COM4", "auto", 115200,[f.Part(0,self.bin)], True))
    def test_sector_overlap(self):
        with self.assertRaises(ValueError):
            f.validate_parts([f.Part(0,self.bin), f.Part(4096,self.bin)])
        f.validate_parts([f.Part(0,self.bin), f.Part(8192,self.bin)])
    def test_manifest(self):
        self.assertEqual(self.write_manifest(self.entry)[0]["files"][0]["offset"], 65536)
        self.assertEqual(self.write_manifest(dict(self.entry, enabled=False)), [])
        with self.assertRaises(ValueError):
            self.write_manifest(dict(self.entry, sha256=""))
        with self.assertRaises(ValueError):
            self.write_manifest(dict(self.entry, asset="../x.bin"))
    def test_download_and_hash(self):
        entry = self.write_manifest(self.entry)[0]
        with patch("flasher.secure_open", return_value=Response(self.bin.read_bytes())):
            parts = f.download_release(entry, self.root, lambda _:None, lambda _:None)
            self.assertEqual(parts[0].path.read_bytes(), self.bin.read_bytes())
        with patch("flasher.secure_open", return_value=Response(b"wrong")):
            with self.assertRaisesRegex(ValueError, "SHA256"):
                f.download_release(entry, self.root, lambda _:None, lambda _:None)
    def test_worker_output(self):
        import types, sys
        fake = types.SimpleNamespace(main=lambda args: print("Test output"))
        log = self.root / "worker.log"
        with patch.dict(sys.modules, {"esptool": fake}):
            self.assertEqual(f.worker_main([str(log), "version"]), 0)
        self.assertIn("Test output", log.read_text())
        def bad(args):
            raise RuntimeError("mock error")
        with patch.dict(sys.modules, {"esptool": types.SimpleNamespace(main=bad)}):
            self.assertEqual(f.worker_main([str(log), "version"]), 1)
        self.assertIn("mock error", log.read_text())

if __name__ == "__main__":
    unittest.main()
