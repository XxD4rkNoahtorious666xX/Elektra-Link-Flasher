import os
import time
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX","1")
from PySide6.QtWidgets import QApplication
from main import Window

class StalledSession:
    def __init__(self):
        self.start=threading.Event()
        self.release_read=threading.Event()
        self.release_close=threading.Event()
        self.close_start=threading.Event()
        self.monitor_calls=0
    def monitor(self):
        self.monitor_calls+=1
        self.start.set()
        self.release_read.wait(5)
        return ["stale log"]
    def close(self):
        self.close_start.set()
        self.release_close.wait(5)

class TestMonitorRecovery(unittest.TestCase):
    def test_blocked_read_and_close_are_off_gui(self):
        app=QApplication.instance() or QApplication([])
        port=SimpleNamespace(device="COM5",description="ESP32",vid=1,hwid="USB")
        with patch("main.list_ports.comports",return_value=[port]),patch.object(Window,"scan"):
            w=Window()
            w.monitor_timer.stop();w.port_timer.stop();w.scan_timer.stop()
            w.apply_ports([port])
            session=StalledSession()
            try:
                w.navigate(5)
                w.events.put(("monitor_connected",(session,"COM5")))
                w.poll()
                self.assertEqual(w.connection_chips["usb"][1].text(),"USB · COM5")
                self.assertEqual(w.connection_chips["monitor"][1].text(),"Monitor · På")
                w.monitor_tick()
                self.assertTrue(session.start.wait(.5))
                w.monitor_tick()
                self.assertEqual(session.monitor_calls,1)
                w.navigate(0)
                self.assertEqual(w.stack.currentIndex(),0)
                # Advance the watchdog without waiting for a real 3s timeout.
                w.monitor_started=time.monotonic()-4
                w.monitor_tick()
                self.assertTrue(session.close_start.wait(.5))
                self.assertIsNone(w.session)
                self.assertIs(w.closing_session,session)
                self.assertFalse(w.usb_monitor_connect.isEnabled())
                w.navigate(5)
                self.assertIn("USB svarer ikke",w.monitor_status.text())
                session.release_read.set();session.release_close.set()
                deadline=time.monotonic()+1
                while w.closing_session is not None and time.monotonic()<deadline:
                    w.poll();app.processEvents();time.sleep(.01)
                self.assertIsNone(w.closing_session)
                self.assertTrue(w.usb_monitor_connect.isEnabled())
                self.assertNotIn("stale log",w.monitor_log.toPlainText())
                self.assertEqual(w.connection_chips["usb"][1].text(),"USB · Feil")
            finally:
                session.release_read.set();session.release_close.set()
                w.close();app.processEvents()

    def test_port_disappears_and_late_result_ignored(self):
        app=QApplication.instance() or QApplication([])
        port=SimpleNamespace(device="COM5",description="ESP32",vid=1,hwid="USB")
        with patch("main.list_ports.comports",return_value=[port]),patch.object(Window,"scan"):
            w=Window()
            w.monitor_timer.stop();w.port_timer.stop();w.scan_timer.stop()
            session=StalledSession();session.release_close.set()
            try:
                w.events.put(("monitor_connected",(session,"COM5")));w.poll()
                w.apply_ports([])
                self.assertIs(w.session,session)
                w.apply_ports([])
                self.assertIsNone(w.session)
                self.assertIn("COM-porten er borte",w.monitor_status.text())
            finally:
                w.close();app.processEvents()
