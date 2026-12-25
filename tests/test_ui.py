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
        app=QApplication.instance() or QApplication([])
        theme.apply(app)
        with patch("main.list_ports.comports",return_value=[SimpleNamespace(device="COM5",description="ESP32",vid=1,hwid="USB")]),patch.object(Window,"scan"):
            w=Window();w.show();app.processEvents()
            deadline=time.monotonic()+1
            while not w.usb_port.currentData() and time.monotonic()<deadline:
                w.poll();app.processEvents();time.sleep(.01)
            self.assertEqual(w.stack.count(),6)
            w.navigate(1);app.processEvents()
            self.assertTrue(w.usb_connect.isEnabled())
            self.assertFalse(w.stack.currentWidget().findChildren(QTabWidget))
            self.assertTrue(w.nav[1].isChecked())
            w.navigate(5);app.processEvents()
            self.assertTrue(w.usb_monitor_connect.isEnabled())
            for i in range(6):
                w.navigate(i);app.processEvents()
                self.assertTrue(w.nav[i].isChecked())
            w.close();app.processEvents()
