"""Framed JSON serial configuration; never logs requests or passwords."""
import json
import time
import uuid
import threading

PREFIX = b"ELINK/1 "
MAX_LINE = 65536

class UsbSession:
    def __init__(self, serial_port):
        self.serial = serial_port
        self.buffer = bytearray()
        self.discard = False
        self.last_log = []
        self.lock = threading.Lock()
        self.closed = False

    @classmethod
    def open(cls, port):
        import serial
        s=serial.Serial(port=None, baudrate=115200, timeout=0.12, write_timeout=3)
        s.port=port
        s.dtr=False
        s.rts=False
        s.open()
        return cls(s)

    def close(self):
        self.closed = True
        # Abort any in-flight I/O where the platform supports cancellation.
        # Called off the GUI thread, including when the driver is unresponsive.
        for method in ("cancel_read", "cancel_write"):
            try:
                cancel = getattr(self.serial, method, None)
                if cancel is not None:
                    cancel()
            except (OSError, NotImplementedError):
                pass
        self.serial.close()

    def lines(self, data):
        for b in data:
            if b == 10:
                if not self.discard:
                    yield bytes(self.buffer).rstrip(b"\r")
                self.buffer.clear()
                self.discard=False
            elif not self.discard:
                if len(self.buffer) >= MAX_LINE:
                    self.discard=True
                    self.buffer.clear()
                else:
                    self.buffer.append(b)

    def read(self):
        raw = self.serial.read(min(4096, max(1,self.serial.in_waiting)))
        return list(self.lines(raw))

    def request(self, op, admin="", config=None, timeout=3, **fields):
        if not self.lock.acquire(timeout=2):
            raise TimeoutError("USB-forbindelsen er opptatt. Prøv igjen.")
        try:
            if self.closed:
                raise ConnectionError("USB-forbindelsen er lukket.")
            return self._request(op, admin, config, timeout, **fields)
        finally:
            self.lock.release()

    def _request(self, op, admin="", config=None, timeout=3, **fields):
        rid=uuid.uuid4().hex
        payload={**fields,"id":rid,"op":op}
        if admin: payload["admin"]=admin
        if config is not None: payload["config"]=config
        packet=PREFIX+json.dumps(payload,ensure_ascii=False,separators=(",",":")).encode()+b"\n"
        if len(packet)>7900:
            raise ValueError("Konfigurasjonen er for stor.")
        if self.serial.write(packet)!=len(packet):
            raise RuntimeError("Ufullstendig USB-sending.")
        # write() already has a timeout. flush() can wait indefinitely for
        # a disconnected Windows driver; a reply confirms delivery instead.
        until=time.monotonic()+timeout
        while time.monotonic()<until:
            if self.closed:
                raise ConnectionError("USB-forbindelsen er lukket.")
            for line in self.read():
                if not line.startswith(PREFIX):
                    if line:
                        self.last_log.append(line.decode("utf-8","replace"))
                        self.last_log=self.last_log[-100:]
                    continue
                try:
                    reply=json.loads(line[len(PREFIX):])
                except (ValueError,UnicodeError):
                    continue
                if not isinstance(reply,dict) or reply.get("id")!=rid:
                    continue
                if reply.get("ok") is not True:
                    raise RuntimeError(str(reply.get("error","USB-forespørsel avvist.")))
                return reply
        raise TimeoutError("Ingen svar fra E-Link over USB. Kontroller firmwaretillegget, kabelen og COM-porten.")

    def monitor(self):
        if not self.lock.acquire(blocking=False):
            return []
        try:
            if self.closed:
                return []
            logs, self.last_log = self.last_log, []
            count=min(4096,self.serial.in_waiting)
            if count:
                for line in self.lines(self.serial.read(count)):
                    if line and not line.startswith(PREFIX):
                        logs.append(line.decode("utf-8","replace"))
            return logs
        finally:
            self.lock.release()

    def hello(self):
        # Some development boards reset on serial open. Only hello is safe to retry.
        for i in range(2):
            try:
                reply=self.request("hello",timeout=2.5)
                if reply.get("product")!="E-Link" or reply.get("protocol")!=1:
                    raise RuntimeError("Ukjent USB-protokoll.")
                return reply
            except TimeoutError:
                if i: raise
        raise TimeoutError("Ingen svar.")
