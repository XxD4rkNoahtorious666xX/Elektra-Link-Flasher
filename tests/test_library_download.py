import hashlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from library_download import Asset, parse_releases, download_asset, _check_url

class Response(io.BytesIO):
    def __init__(self,data,content_type="application/octet-stream",length=None):
        super().__init__(data)
        self.headers={"Content-Type":content_type}
        if length is not None:self.headers["Content-Length"]=str(length)

class ReleaseTests(unittest.TestCase):
    def test_parse(self):
        sha="a"*64
        data=[{"tag_name":"v0.2.0","assets":[
            {"name":"elink-0.2.0-cp312-cp312-win_amd64.whl","size":123,"digest":"sha256:"+sha},
            {"name":"E-Link.zip","size":456},
            {"name":"../oops.zip","size":5},
            {"name":"installer.exe","size":5},
            {"name":"CON.zip","size":5},
            {"name":"bad.whl","size":0}]},
            {"tag_name":"v0.3.0","draft":True}]
        releases=parse_releases(data)
        self.assertEqual(len(releases),1)
        self.assertEqual(len(releases[0].assets),3)
        self.assertEqual(releases[0].assets[0].digest,sha)
        self.assertIn("XxD4rkNoahtorious666xX/ELink-library",releases[0].assets[0].url)
        self.assertIn("/zipball/v0.2.0",releases[0].assets[-1].url)
    def test_redirect_security(self):
        for url in ("http://github.com/x","https://evil.test/a","https://github.com@evil.test/a"):
            with self.assertRaises(ValueError):_check_url(url)
        self.assertEqual(_check_url("https://codeload.github.com/a"),"https://codeload.github.com/a")
    def test_download_verified(self):
        d=b"example wheel contents"
        a=Asset("elink.whl","https://github.com/x","Python wheel",len(d),hashlib.sha256(d).hexdigest())
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"elink.whl";progress=[]
            with patch("library_download._open",return_value=Response(d,length=len(d))):
                result,verified=download_asset(a,path,lambda n,t:progress.append((n,t)))
            self.assertTrue(verified);self.assertEqual(result.read_bytes(),d)
            self.assertEqual(progress[-1],(len(d),len(d)))
    def test_hash_failure_keeps_original(self):
        a=Asset("elink.whl","https://github.com/x","Python wheel",3,"a"*64)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"elink.whl";path.write_bytes(b"old")
            with patch("library_download._open",return_value=Response(b"new")):
                with self.assertRaisesRegex(ValueError,"SHA-256"):download_asset(a,path)
            self.assertEqual(path.read_bytes(),b"old")
            self.assertEqual(list(Path(tmp).iterdir()),[path])
    def test_incomplete(self):
        a=Asset("source.zip","https://github.com/x","Kildekode",12)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"source.zip"
            with patch("library_download._open",return_value=Response(b"short")):
                with self.assertRaisesRegex(ValueError,"ufullstendig"):download_asset(a,path)
            self.assertFalse(path.exists())
    def test_http_html(self):
        a=Asset("source.zip","https://github.com/x","Kildekode")
        with tempfile.TemporaryDirectory() as tmp:
            with patch("library_download._open",return_value=Response(b"<html>",content_type="text/html")):
                with self.assertRaisesRegex(ValueError,"nettside"):download_asset(a,Path(tmp)/"source.zip")

if __name__=="__main__":unittest.main()
