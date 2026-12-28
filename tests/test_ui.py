import importlib.util
import os
import time
import unittest
from unittest.mock import patch
from types import SimpleNamespace
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX","1")

@unittest.skipUnless(importlib.util.find_spec("PySide6") and importlib.util.find_spec("serial"),"Qt/pyserial not installed")
class UiSmoke(unittest.TestCase):
    def test_navigation(self):
        from PySide6.QtWidgets import QApplication,QTabWidget
        from main import Window
        import theme
        from library_download import Release, Asset
        app=QApplication.instance() or QApplication([])
        theme.apply(app)
        release=Release("v0.2.0","Test release",False,(
            Asset("elink-0.2.0-py3-none-any.whl","https://github.com/example/test/releases/download/v0.2.0/elink.whl","Python wheel",42),
        ))
        # Smoke tests must not call GitHub or perform real discovery.
        with patch("main.list_ports.comports",return_value=[SimpleNamespace(device="COM5",description="ESP32",vid=1,hwid="USB")]),patch.object(Window,"scan"),patch("library_page.fetch_releases",return_value=[release]) as fetch:
            w=Window();w.show();app.processEvents()
            deadline=time.monotonic()+1
            while not w.usb_port.currentData() and time.monotonic()<deadline:
                w.poll();app.processEvents();time.sleep(.01)
            self.assertEqual(w.stack.count(),7)
            self.assertEqual(len(w.nav),7)
            self.assertIs(w.stack.widget(6),w.library_page)
            w.navigate(1);app.processEvents()
            self.assertTrue(w.usb_connect.isEnabled())
            self.assertFalse(w.stack.currentWidget().findChildren(QTabWidget))
            self.assertTrue(w.nav[1].isChecked())
            w.navigate(5);app.processEvents()
            self.assertTrue(w.usb_monitor_connect.isEnabled())
            for i in range(7):
                w.navigate(i);app.processEvents()
                self.assertTrue(w.nav[i].isChecked())
            deadline=time.monotonic()+3
            while w.library_page.busy and time.monotonic()<deadline:
                app.processEvents();time.sleep(.01)
            self.assertFalse(w.library_page.busy)
            fetch.assert_called_once_with()
            self.assertIs(w.stack.currentWidget(),w.library_page)
            self.assertEqual(w.library_page.version.count(),1)
            self.assertEqual(w.library_page.files.count(),1)
            self.assertTrue(w.library_page.download.isEnabled())
            w.close();app.processEvents()
