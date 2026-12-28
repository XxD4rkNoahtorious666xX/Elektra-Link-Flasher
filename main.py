from __future__ import annotations
import sys
if __name__=="__main__" and len(sys.argv)>2 and sys.argv[1]=="--esptool-worker":
    from flasher import worker_main
    raise SystemExit(worker_main(sys.argv[2:]))


import json
import queue
import threading
import time
import tempfile
from pathlib import Path
from PySide6.QtCore import Qt,QTimer,QSize,QSettings
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QFrame,QVBoxLayout,QHBoxLayout,QFormLayout,
    QLabel,QPushButton,QComboBox,QProgressBar,QPlainTextEdit,QStackedWidget,QTableWidget,QTableWidgetItem,
    QHeaderView,QLineEdit,QSpinBox,QMessageBox,QFileDialog,QInputDialog,QCheckBox,QScrollArea,QTabWidget,
    QAbstractItemView)
from serial.tools import list_ports
import theme
import palette
from nav_icons import icon as nav_icon
from app_icon import app_icon,set_windows_app_id
import simple_backend as sb
import flasher as fw
from usb_protocol import UsbSession
from web_bridge import Bridge
from device_web import DeviceView
import network
from library_page import LibraryPage
from config import VERSION,CATALOG_URL

def label(text="",name=""):
    w=QLabel(text)
    w.setWordWrap(True)
    if name: w.setObjectName(name)
    return w

def button(text,fn,primary=False):
    w=QPushButton(text)
    if primary:w.setObjectName("primary")
    w.clicked.connect(fn)
    return w

def row(*items):
    l=QHBoxLayout()
    for item in items:
        if item is None:l.addStretch()
        else:l.addWidget(item)
    return l

def card():
    w=QFrame();w.setObjectName("card")
    l=QVBoxLayout(w);l.setContentsMargins(18,17,18,17);l.setSpacing(12)
    return w,l

def page(title,sub):
    w=QWidget();l=QVBoxLayout(w);l.setContentsMargins(26,22,26,22);l.setSpacing(14)
    l.addWidget(label(title,"title"))
    l.addWidget(label(sub,"muted"))
    return w,l

class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Elektra E-Link Manager")
        self.resize(1120,760);self.setMinimumSize(850,620)
        ico=app_icon()
        if not ico.isNull():self.setWindowIcon(ico)
        self.events=queue.Queue()
        self.busy=False
        self.scanning=False
        self.session=None
        self.session_port=None
        self.bridge=None
        self.monitor_pending=None
        self.monitor_started=0.0
        self.closing_session=None
        self.port_scan_pending=False
        self.port_cache=[]
        self.port_missing_count=0
        self.web_kind=None
        self.web_target=""
        self.web_loaded=None
        self.network_checked=False
        self.usb_mode=None
        self.usb_error=False
        self.devices={}
        self.parts=[]
        self.releases=[]
        self.root=QWidget();self.setCentralWidget(self.root)
        root_layout=QVBoxLayout(self.root);root_layout.setContentsMargins(10,10,10,8);root_layout.setSpacing(8)
        outer=QHBoxLayout();outer.setSpacing(8);root_layout.addLayout(outer,1)
        side=QFrame();side.setObjectName("sidebar");side.setFixedWidth(218)
        nav=QVBoxLayout(side);nav.setContentsMargins(9,12,9,12);nav.setSpacing(5)
        brand=QHBoxLayout();brand.setContentsMargins(5,1,0,4);brand.setSpacing(8)
        logo=QLabel();logo.setFixedSize(34,34)
        ico=app_icon()
        logo.setPixmap((ico if not ico.isNull() else nav_icon("link",palette.ACCENT,32)).pixmap(32,32))
        brand.addWidget(logo)
        brand_names=QVBoxLayout();brand_names.setSpacing(0)
        brand_names.addWidget(label("E-LINK","brandTitle"));brand_names.addWidget(label("DEVICE MANAGER","brandSub"))
        brand.addLayout(brand_names,1);nav.addLayout(brand)
        scroll=QScrollArea();scroll.setObjectName("navScroll");scroll.viewport().setObjectName("navViewport");scroll.setWidgetResizable(True);scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        nav_content=QWidget();nav_content.setObjectName("navContents")
        group_layout=QVBoxLayout(nav_content);group_layout.setContentsMargins(0,4,0,6);group_layout.setSpacing(4)
        self.stack=QStackedWidget()
        self.nav=[None]*7
        self.nav_kinds=["download","usb","network","settings","web","monitor","download"]
        groups=[("ENHETER",[(0,"Installasjon"),(1,"USB-konfigurasjon"),(2,"Nettverk"),(4,"Webgrensesnitt")]),
                ("UTVIKLING",[(6,"Biblioteker")]),
                ("SYSTEM",[(5,"Seriell monitor"),(3,"Avansert")])]
        for heading,items in groups:
            group_layout.addSpacing(8)
            heading_label=label(heading,"navGroup");heading_label.setContentsMargins(7,0,0,0);group_layout.addWidget(heading_label)
            for i,title in items:
                b=button(title,lambda checked=False,n=i:self.navigate(n));b.setObjectName("nav");b.setCheckable(True);b.setMinimumHeight(38)
                b.setIconSize(QSize(18,18));self.nav[i]=b;group_layout.addWidget(b)
        group_layout.addStretch();scroll.setWidget(nav_content);nav.addWidget(scroll,1)
        divider=QFrame();divider.setObjectName("navDivider");nav.addWidget(divider)
        self.nav_status=label("USB frakoblet","navStatus");self.nav_status.setContentsMargins(5,5,5,1);nav.addWidget(self.nav_status)
        version_label=label("Versjon "+VERSION,"navStatus");version_label.setContentsMargins(5,0,5,2);nav.addWidget(version_label)
        outer.addWidget(side);outer.addWidget(self.stack,1)
        self.make_install()
        self.make_usb()
        self.make_network()
        self.make_advanced()
        self.make_web()
        self.make_monitor()
        self.library_page=LibraryPage(self)
        self.stack.addWidget(self.library_page)
        self.make_connection_bar(root_layout)
        self.monitor_toggle.toggled.connect(self.update_connection_bar)
        self.navigate(0)
        self.refresh_ports()
        self.timer=QTimer(self);self.timer.timeout.connect(self.poll);self.timer.start(70)
        self.port_timer=QTimer(self);self.port_timer.timeout.connect(self.refresh_ports);self.port_timer.start(1000)
        self.scan_timer=QTimer(self);self.scan_timer.timeout.connect(self.auto_scan);self.scan_timer.start(15000)
        self.monitor_timer=QTimer(self);self.monitor_timer.timeout.connect(self.monitor_tick);self.monitor_timer.start(400)
        self.update_controls()
        QTimer.singleShot(0,self.auto_scan)

    def make_connection_bar(self,layout):
        bar=QFrame();bar.setObjectName("connectionBar")
        bar.setStyleSheet(f"QFrame#connectionBar {{background:{palette.PANEL};border-radius:8px;}}"
                          f"QFrame#connectionChip {{background:{palette.BACKGROUND};border:1px solid {palette.BORDER};border-radius:6px;}}"
                          "QFrame#connectionChip QLabel {background:transparent;border:none;}")
        line=QHBoxLayout(bar);line.setContentsMargins(6,5,6,5);line.setSpacing(6)
        self.connection_chips={}
        for key in ("usb","monitor","web","network","ports"):
            chip=QFrame();chip.setObjectName("connectionChip")
            row_layout=QHBoxLayout(chip);row_layout.setContentsMargins(8,4,8,4);row_layout.setSpacing(6)
            dot=QLabel("●");dot.setFixedWidth(12)
            title=QLabel("");row_layout.addWidget(dot);row_layout.addWidget(title,1)
            line.addWidget(chip,1);self.connection_chips[key]=(dot,title)
        layout.addWidget(bar)
        self.update_connection_bar()

    def update_connection_bar(self,*_):
        if not hasattr(self,"connection_chips"):return
        def show(key,text,color,tip):
            dot,title=self.connection_chips[key]
            dot.setStyleSheet("color:"+color+";")
            title.setText(text);title.setToolTip(tip);dot.setToolTip(tip)
        if self.session:
            mode="Monitor" if self.usb_mode=="monitor" else "Konfigurasjon"
            show("usb","USB · "+str(self.session_port),palette.SUCCESS,mode+" via "+str(self.session_port))
        elif self.closing_session:
            show("usb","USB · Kobler fra",palette.ACCENT,"Venter på at USB-driveren skal lukke forbindelsen.")
        else:
            show("usb","USB · Feil" if self.usb_error else "USB · Av",
                 palette.DANGER if self.usb_error else palette.MUTED,self.usb_status.text())
        enabled=self.session is not None and self.monitor_toggle.isChecked()
        show("monitor","Monitor · "+("På" if enabled else "Pause" if self.session else "Av"),
             palette.SUCCESS if enabled else palette.MUTED,"Seriell logg · 115200 baud")
        if self.web_kind:
            target="USB" if self.web_kind=="usb" else "LAN"
            text="Web · "+("Feil" if self.web_loaded is False else target)
            show("web",text,palette.DANGER if self.web_loaded is False else palette.SUCCESS if self.web_loaded else palette.ACCENT,
                 self.web_target or self.web_label.text())
        else:show("web","Web · Av",palette.MUTED,"Ingen enhet åpnet i webgrensesnittet.")
        show("network","Nettverk · "+("Søker" if self.scanning else str(len(self.devices)) if self.network_checked else "–"),
             palette.ACCENT if self.scanning else palette.SUCCESS if self.devices else palette.MUTED,
             "Antall E-Link-enheter funnet ved siste nettverkssøk; ikke aktive USB-forbindelser.")
        show("ports","COM · "+str(len(self.port_cache)),palette.SUCCESS if self.port_cache else palette.MUTED,
             "\n".join(p.device+" — "+p.description for p in self.port_cache) or "Ingen COM-porter funnet.")

    def navigate(self,i):
        self.stack.setCurrentIndex(i)
        for j,b in enumerate(self.nav):
            b.setChecked(i==j)
            b.setIcon(nav_icon(self.nav_kinds[j],palette.ACCENT if i==j else palette.MUTED))
        if i==2 and not self.devices and not self.scanning:self.scan()
        if i==6:self.library_page.activate()

    def make_install(self):
        w,l=page("Installer E-Link","Koble til ESP32 med USB og trykk Download.")
        c,cl=card();cl.addWidget(label("USB-enhet","section"))
        self.install_port=QComboBox();self.install_port.setPlaceholderText("Koble til en ESP32 eller velg port");self.install_port.currentIndexChanged.connect(self.update_controls)
        cl.addWidget(self.install_port)
        self.fw_info=label("Nyeste kompatible firmware fra GitHub","muted");cl.addWidget(self.fw_info)
        self.download=button("Download",self.install,True);self.download.setMinimumHeight(52);cl.addWidget(self.download)
        cl.addWidget(label("Eksisterende innstillinger kan bli overskrevet av en full BIN-fil.","muted"))
        l.addWidget(c)
        self.progress=QProgressBar();self.progress.setRange(0,100);self.progress.setValue(0);l.addWidget(self.progress)
        self.install_status=label("Koble ESP32 til USB.");l.addWidget(self.install_status)
        self.install_log=QPlainTextEdit();self.install_log.setReadOnly(True);self.install_log.setMaximumBlockCount(2000);self.install_log.hide()
        self.details_button=button("Vis detaljer",self.toggle_details);l.addLayout(row(self.details_button,None))
        l.addWidget(self.install_log,1);l.addStretch()
        self.stack.addWidget(w)

    def toggle_details(self):
        visible=self.install_log.isHidden()
        self.install_log.setVisible(visible);self.details_button.setText("Skjul detaljer" if visible else "Vis detaljer")

    def make_usb(self):
        w,l=page("USB-konfigurasjon","Koble E-Link til USB for å åpne enhetens eget webgrensesnitt, selv uten Wi-Fi.")
        c,cl=card();cl.addWidget(label("USB-tilkobling","section"))
        self.usb_port=QComboBox();self.usb_port.setPlaceholderText("Velg USB-port");self.usb_port.setMinimumWidth(180);self.usb_port.currentIndexChanged.connect(self.update_controls)
        self.usb_connect=button("Koble til",self.connect_usb,True)
        self.usb_disconnect=button("Koble fra",self.disconnect_usb)
        cl.addLayout(row(self.usb_port,self.usb_connect,self.usb_disconnect))
        self.usb_status=label("Frakoblet","muted");cl.addWidget(self.usb_status)
        self.usb_web_button=button("Åpne webgrensesnitt",self.open_usb_web,True);self.usb_web_button.setMinimumHeight(44)
        cl.addWidget(self.usb_web_button)
        l.addWidget(c);l.addStretch()
        self.stack.addWidget(w)

    def make_monitor(self):
        w,l=page("Seriell monitor","Les enhetens serielle logg. USB-konfigurasjonen bruker webgrensesnittet.")
        c,cl=card()
        self.monitor_port=QComboBox();self.monitor_port.setPlaceholderText("Velg USB-port")
        self.monitor_port.currentIndexChanged.connect(self.update_controls)
        self.usb_monitor_connect=button("Koble til monitor",self.connect_monitor,True)
        self.monitor_disconnect=button("Koble fra",self.disconnect_usb)
        cl.addLayout(row(self.monitor_port,self.usb_monitor_connect,self.monitor_disconnect))
        self.monitor_status=label("Frakoblet","muted");cl.addWidget(self.monitor_status)
        l.addWidget(c)
        self.monitor_log=QPlainTextEdit();self.monitor_log.setReadOnly(True);self.monitor_log.setMaximumBlockCount(2000)
        l.addWidget(self.monitor_log,1)
        self.monitor_toggle=QCheckBox("Vis seriell logg fortløpende (115200 baud)");self.monitor_toggle.setChecked(True)
        l.addLayout(row(self.monitor_toggle,None,button("Tøm logg",self.monitor_log.clear)))
        self.stack.addWidget(w)

    def make_network(self):
        w,l=page("Enheter på nettverket","Oppdager E-Link-enheter via bibliotekets UDP-discovery.")
        self.network_status=label("Klar.","muted")
        self.scan_button=button("Oppdater",self.scan,True)
        self.auto_refresh=QCheckBox("Automatisk oppdatering");self.auto_refresh.setChecked(True)
        l.addLayout(row(self.network_status,None,self.auto_refresh,self.scan_button))
        self.search_port=QSpinBox();self.search_port.setRange(1,65535)
        self.search_port.setValue(QSettings("Elektra","E-Link Manager").value("searchPort",25001,type=int))
        self.search_port.setToolTip("Samme UDP-søkeport som E-Link-enhetene.")
        self.search_port.valueChanged.connect(lambda port:QSettings("Elektra","E-Link Manager").setValue("searchPort",port))
        l.addLayout(row(label("Søkeport (UDP)"),self.search_port,None))
        l.addWidget(label("Søkeporten må være lik på alle E-Link-enheter du vil oppdage. Eldre ESP-er kan også oppdages via mDNS.","muted"))
        self.table=QTableWidget(0,7);self.table.setHorizontalHeaderLabels(["Navn","E-Link-ID","IP-adresse","Vertsnavn","Brikke","Firmware","Status"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows);self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.cellDoubleClicked.connect(lambda *_:self.open_web());l.addWidget(self.table,1)
        self.manual_ip=QLineEdit();self.manual_ip.setPlaceholderText("IP-adresse, f.eks. 192.168.1.42")
        self.manual_button=button("Finn IP",self.find_ip)
        self.open_web_button=button("Åpne webgrensesnitt",self.open_web,True)
        self.open_web_button.setEnabled(False)
        self.table.itemSelectionChanged.connect(self.update_web_button)
        l.addLayout(row(self.manual_ip,self.manual_button,self.open_web_button))
        l.addWidget(label("Søk gjelder lokalnettet. Bruk Finn IP hvis UDP/mDNS er blokkert. E-Link-enheter uten HTTP vises også, men har ikke et bekreftet webgrensesnitt.","muted"))
        self.stack.addWidget(w)

    def make_web(self):
        w,l=page("E-Link webgrensesnitt","Samme grensesnitt fra enheten, over USB eller lokalnett.")
        self.web_label=label("Velg en enhet under USB eller Nettverk.","muted")
        self.web_reload=button("Last inn på nytt",lambda:self.device_view.reload())
        self.web_disconnect=button("Koble fra USB",self.disconnect_usb)
        self.web_reload.setEnabled(False);self.web_disconnect.setEnabled(False)
        l.addLayout(row(self.web_label,None,self.web_reload,self.web_disconnect))
        self.device_view=DeviceView(w)
        self.device_view.loadFinished.connect(self.web_finished)
        l.addWidget(self.device_view,1);self.stack.addWidget(w)

    def web_finished(self, ok):
        if self.web_kind:
            self.web_loaded=bool(ok)
            if not ok:self.web_label.setText("Kunne ikke laste siden. Kontroller forbindelsen, og prøv Last inn på nytt.")
            self.update_connection_bar()

    def open_usb_web(self):
        if not self.bridge:return
        self.web_kind="usb";self.web_target=str(self.session_port);self.web_loaded=None
        self.update_connection_bar()
        self.web_label.setText("USB · "+str(self.session_port)+" · Etter omstart: vent og last inn på nytt, eller koble til igjen.")
        self.web_reload.setEnabled(True);self.web_disconnect.setEnabled(True)
        self.device_view.open_device(self.bridge.url+"/")
        self.navigate(4)

    def make_advanced(self):
        w,l=page("Avansert flashing","Manuell firmware, versjonsvalg og enhetsinformasjon.")
        c,cl=card()
        self.adv_port=QComboBox();self.adv_port.setPlaceholderText("COM-port");self.adv_chip=QComboBox();self.adv_chip.addItems(fw.CHIPS)
        self.adv_baud=QComboBox();self.adv_baud.addItems([str(v) for v in fw.BAUDS]);self.adv_baud.setCurrentText("460800")
        cl.addLayout(row(self.adv_port,self.adv_chip,self.adv_baud))
        self.catalog=QLineEdit(CATALOG_URL)
        self.fetch=button("Hent katalog",self.fetch_catalog)
        cl.addLayout(row(self.catalog,self.fetch));self.release_combo=QComboBox();self.release_combo.setPlaceholderText("Velg firmwareversjon");cl.addWidget(self.release_combo)
        self.remote_flash=button("Flash valgt release",lambda:self.manual_flash(True))
        cl.addLayout(row(None,self.remote_flash))
        self.parts_table=QTableWidget(0,2);self.parts_table.setHorizontalHeaderLabels(["Adresse","BIN-fil"]);self.parts_table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeMode.Stretch)
        self.parts_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers);self.parts_table.setMaximumHeight(160)
        cl.addWidget(self.parts_table)
        self.add_part=button("Legg til BIN",self.add_bin);self.del_part=button("Fjern valgt",self.delete_bin)
        self.erase=QCheckBox("Slett hele flashminnet først")
        cl.addLayout(row(self.add_part,self.del_part,None,self.erase))
        self.local_flash=button("Flash lokale filer",lambda:self.manual_flash(False),True)
        self.identify=button("Les enhetsinfo",self.identify_port);self.erase_button=button("Slett flashminne",self.erase_port)
        cl.addLayout(row(self.identify,self.erase_button,None,self.local_flash))
        l.addWidget(c)
        self.adv_log=QPlainTextEdit();self.adv_log.setReadOnly(True);self.adv_log.setMaximumBlockCount(2000);l.addWidget(self.adv_log,1)
        self.stack.addWidget(w)

    def refresh_ports(self):
        if self.busy or self.closing_session or self.port_scan_pending:return
        self.port_scan_pending=True
        def run():
            try:self.emit("ports_found",list(list_ports.comports()))
            except Exception:self.emit("ports_failed",None)
        threading.Thread(target=run,daemon=True).start()

    def apply_ports(self,ports):
        self.port_cache=ports
        self.update_connection_bar()
        if self.session:
            self.port_missing_count=0 if any(p.device==self.session_port for p in ports) else self.port_missing_count+1
            if self.port_missing_count>=2:
                self.disconnect_usb("COM-porten er borte. Vent til ESP-en er klar, og koble til på nytt.")
            return
        if self.busy or self.closing_session:return
        for combo in (self.install_port,self.usb_port,self.adv_port,self.monitor_port):
            old=combo.currentData()
            devices=[(p.device+" — "+p.description,p.device) for p in ports]
            if [(combo.itemText(i),combo.itemData(i)) for i in range(combo.count())]==devices:continue
            combo.blockSignals(True);combo.clear()
            for name,dev in devices:combo.addItem(name,dev)
            chosen=sb.select_port(ports,old);combo.setCurrentIndex(combo.findData(chosen) if chosen else -1);combo.blockSignals(False)
        if self.progress.value()==0:
            if not ports:self.install_status.setText("Koble ESP32 til USB.")
            elif not self.install_port.currentData():self.install_status.setText("Velg riktig USB-port.")
            else:self.install_status.setText("Klar. Trykk Download.")
        self.update_controls()

    def update_controls(self,*_):
        if not hasattr(self,"monitor_port"):return
        idle=not self.busy;free=idle and self.session is None and self.closing_session is None
        self.download.setEnabled(free and bool(self.install_port.currentData()))
        self.usb_connect.setEnabled(free and bool(self.usb_port.currentData()))
        self.usb_monitor_connect.setEnabled(free and bool(self.monitor_port.currentData()))
        self.usb_disconnect.setEnabled(idle and self.session is not None)
        self.monitor_disconnect.setEnabled(idle and self.session is not None)
        self.usb_web_button.setEnabled(idle and self.bridge is not None)
        self.web_disconnect.setEnabled(idle and self.web_kind=="usb" and self.session is not None)
        for w in (self.install_port,self.adv_port,self.usb_port,self.monitor_port,self.adv_chip,self.adv_baud,self.catalog,self.fetch,self.release_combo,self.remote_flash,self.add_part,self.del_part,self.erase,self.local_flash,self.identify,self.erase_button):w.setEnabled(free)
        if self.session:
            self.nav_status.setText("USB · "+str(self.session_port))
            self.monitor_status.setText("Tilkoblet · "+str(self.session_port))
        elif self.closing_session:
            self.nav_status.setText("USB kobler fra …")
        else:
            self.nav_status.setText("USB frakoblet")
        self.update_connection_bar()

    def job(self,fn,kind):
        if self.busy:return
        self.busy=True;self.update_controls()
        def run():
            try:self.events.put((kind,fn()))
            except Exception as e:self.events.put(("error",str(e)))
        threading.Thread(target=run,daemon=True).start()

    def emit(self,kind,value):self.events.put((kind,value))
    def log(self,s):self.emit("log",s)
    def install(self):
        port=self.install_port.currentData()
        if not port or self.session:return
        original=next((p for p in self.port_cache if p.device==port),None)
        if original is None:return
        self.progress.setValue(0);self.install_status.setText("Kobler til …")
        def check():
            import time
            for _ in range(12):
                found=next((p for p in list_ports.comports() if p.device==port),None)
                if found is not None:
                    if found.hwid!=original.hwid:break
                    return
                time.sleep(.4)
            raise RuntimeError("USB-enheten er frakoblet eller har byttet COM-port.")
        self.job(lambda:sb.install(port,self.log,lambda v:self.emit("progress",v),lambda v:self.emit("status",v),lambda c,v:self.emit("release",(c,v)),check),"installed")

    def connect_usb(self):
        port=self.usb_port.currentData()
        if not port:return
        self.usb_error=False
        self.usb_status.setText("Kobler til …")
        def run():
            session=UsbSession.open(port)
            try:return session,port,session.hello()
            except Exception:
                session.close();raise
        self.job(run,"usb_connected")

    def connect_monitor(self):
        port=self.monitor_port.currentData()
        if port:
            self.usb_error=False
            self.monitor_status.setText("Kobler til …")
            self.job(lambda:(UsbSession.open(port),port),"monitor_connected")

    def disconnect_usb(self, reason=""):
        # QPushButton.clicked may supply a bool instead of a reason.
        if not isinstance(reason,str):reason=""
        if not self.session or self.busy:return
        session,bridge=self.session,self.bridge
        self.session=None;self.session_port=None;self.bridge=None;self.usb_mode=None
        self.closing_session=session
        self.usb_error=bool(reason)
        self.monitor_pending=None
        if self.web_kind=="usb":
            self.web_kind=None;self.web_target="";self.web_loaded=None
            self.device_view.clear_device()
            self.web_label.setText("USB frakoblet.")
            self.web_reload.setEnabled(False)
        message=reason or "Kobler fra …"
        self.usb_status.setText(message);self.monitor_status.setText(message)
        if reason:self.monitor_log.appendPlainText("[USB] "+reason)
        self.update_controls()
        # Never wait for the Windows serial driver or HTTP server on the Qt thread.
        def run():
            error=""
            try:session.close()
            except Exception as e:error=str(e)
            finally:
                if bridge:
                    try:bridge.close()
                    except Exception as e:error=error or str(e)
                self.emit("usb_closed",(session,reason,error))
        threading.Thread(target=run,daemon=True).start()

    def monitor_tick(self):
        if not self.session or self.busy:return
        if self.monitor_pending is not None:
            if time.monotonic()-self.monitor_started>3:
                self.disconnect_usb("USB svarer ikke. Vent til ESP-en er klar, og koble til på nytt.")
            return
        session=self.session
        self.monitor_pending=session
        self.monitor_started=time.monotonic()
        # Even if the monitor page is hidden, detect port failures.
        # Only one read per session can be queued at a time.
        def run():
            try:self.emit("monitor_result",(session,session.monitor(),None))
            except Exception as e:self.emit("monitor_result",(session,[],str(e)))
        threading.Thread(target=run,daemon=True).start()

    def scan(self):
        if self.scanning:return
        self.scanning=True;self.scan_button.setEnabled(False);self.manual_button.setEnabled(False);self.network_status.setText("Søker på nettverket …")
        self.update_connection_bar()
        port=self.search_port.value();self.search_port.setEnabled(False)
        def run():
            try:self.emit("scan_done",network.discover(search_port=port))
            except Exception as e:self.emit("scan_error",str(e))
        threading.Thread(target=run,daemon=True).start()
    def auto_scan(self):
        if self.auto_refresh.isChecked():self.scan()
    def find_ip(self):
        if self.scanning:return
        ip=self.manual_ip.text().strip()
        if not ip:return
        self.scanning=True;self.scan_button.setEnabled(False);self.manual_button.setEnabled(False)
        self.update_connection_bar()
        def run():
            try:self.emit("ip_done",network.get_status(ip))
            except Exception as e:self.emit("scan_error",str(e))
        threading.Thread(target=run,daemon=True).start()
    def show_devices(self):
        selected=self.selected_device()
        self.table.clearSelection()
        self.visible_devices=sorted(self.devices.values(),key=lambda v:(v.name.casefold(),v.ip,v.elink_id))
        self.table.setRowCount(len(self.visible_devices))
        for i,d in enumerate(self.visible_devices):
            for j,value in enumerate((d.name,d.elink_id or "—",d.ip,d.hostname,d.chip,d.version,d.state)):
                self.table.setItem(i,j,QTableWidgetItem(value))
            if selected and d.key==selected.key:self.table.selectRow(i)
        self.update_web_button()
        self.network_status.setText(f"{len(self.devices)} E-Link-enheter funnet.")
        self.update_connection_bar()
    def selected_device(self):
        rownum=self.table.currentRow()
        devices=getattr(self,"visible_devices",[])
        if self.table.selectedItems() and 0<=rownum<len(devices):
            return devices[rownum]
        return None
    def update_web_button(self):
        device=self.selected_device()
        self.open_web_button.setEnabled(bool(device and device.web_available))
    def open_web(self):
        device=self.selected_device()
        if device and device.web_available:
            ip=device.ip
            self.web_kind="network";self.web_target=ip;self.web_loaded=None
            self.update_connection_bar()
            self.web_label.setText("Lokalnett · "+ip)
            self.web_reload.setEnabled(True);self.web_disconnect.setEnabled(False)
            self.device_view.open_device("http://"+ip+"/")
            self.navigate(4)

    def fetch_catalog(self):
        src=self.catalog.text().strip()
        if not src:return
        self.job(lambda:fw.load_manifest(src),"catalog")
    def add_bin(self):
        path,_=QFileDialog.getOpenFileName(self,"Velg firmware","","BIN (*.bin)")
        if not path:return
        val,ok=QInputDialog.getText(self,"Flashadresse","Adresse fra firmwarebygget:")
        if not ok:return
        try:
            new=self.parts+[fw.Part(fw.parse_offset(val),Path(path))];fw.validate_parts(new);self.parts=new;self.render_parts()
        except Exception as e:QMessageBox.warning(self,"Ugyldig fil",str(e))
    def delete_bin(self):
        i=self.parts_table.currentRow()
        if i>=0:self.parts.pop(i);self.render_parts()
    def render_parts(self):
        self.parts_table.setRowCount(len(self.parts))
        for i,p in enumerate(self.parts):
            self.parts_table.setItem(i,0,QTableWidgetItem(hex(p.offset)));self.parts_table.setItem(i,1,QTableWidgetItem(str(p.path)))
    def manual_flash(self,remote):
        port=self.adv_port.currentData();chip=self.adv_chip.currentText();baud=int(self.adv_baud.currentText());erase=self.erase.isChecked()
        if not port:return
        entry=None
        if remote:
            i=self.release_combo.currentIndex()
            if i<0:return
            entry=self.releases[i];chip=entry["chip"];baud=entry["baud"]
        parts=self.parts.copy()
        if not remote and not parts:return
        if QMessageBox.question(self,"Bekreft flashing","Skrive firmware til "+port+"? Innstillinger kan gå tapt."+(" HELE flashminnet slettes." if erase else ""))!=QMessageBox.StandardButton.Yes:return
        def run():
            with tempfile.TemporaryDirectory() as tmp:
                selected=fw.download_release(entry,tmp,self.log,lambda _:None) if entry else parts
                fw.run_esptool(fw.flash_args(port,chip,baud,selected,erase),self.log,lambda _:None)
        self.job(run,"manual_done")
    def identify_port(self):
        port=self.adv_port.currentData()
        if port:self.job(lambda:fw.run_esptool(fw.base_args(port,"auto",115200)+["flash_id"],self.log,lambda _:None),"manual_done")
    def erase_port(self):
        port=self.adv_port.currentData()
        if port and QMessageBox.question(self,"Slett flash","Slette ALL firmware og alle innstillinger på "+port+"?")==QMessageBox.StandardButton.Yes:
            self.job(lambda:fw.run_esptool(fw.base_args(port,"auto",115200)+["erase_flash"],self.log,lambda _:None),"manual_done")

    def poll(self):
        for _ in range(300):
            try:k,v=self.events.get_nowait()
            except queue.Empty:break
            if k in ("ports_found","ports_failed"):
                self.port_scan_pending=False
                if k=="ports_found":self.apply_ports(v)
                continue
            if k=="monitor_result":
                session,lines,error=v
                if session is not self.session or session is not self.monitor_pending:continue
                self.monitor_pending=None
                if error is not None:
                    self.disconnect_usb("USB-forbindelsen brutt. Vent til ESP-en er klar, og koble til på nytt.")
                elif lines and self.monitor_toggle.isChecked():
                    self.monitor_log.appendPlainText("\n".join(lines))
                continue
            if k=="usb_closed":
                session,reason,error=v
                if session is not self.closing_session:continue
                self.closing_session=None
                self.usb_error=bool(reason or error)
                status=reason or ("Feil ved frakobling. Kontroller USB-kabelen." if error else "Frakoblet")
                self.usb_status.setText(status);self.monitor_status.setText(status)
                self.update_controls();self.refresh_ports()
                continue
            if k=="log":self.install_log.appendPlainText(v);self.adv_log.appendPlainText(v);continue
            if k=="status":self.install_status.setText(v);continue
            if k=="progress":self.progress.setValue(max(self.progress.value(),int(v)));continue
            if k=="release":self.fw_info.setText(f"E-Link {v[1]} · {sb.DISPLAY[v[0]]}");continue
            if k.startswith("scan_") or k=="ip_done":
                self.scanning=False;self.scan_button.setEnabled(True);self.manual_button.setEnabled(True);self.search_port.setEnabled(True)
                if k=="scan_done":
                    self.network_checked=True;self.devices={d.key:d for d in v.devices};self.show_devices()
                    if v.warnings:self.network_status.setText(f"{len(self.devices)} enheter. "+"; ".join(v.warnings))
                elif k=="ip_done":
                    if v:
                        self.network_checked=True
                        # Upgrade matching row from a passive discovery, if present.
                        matches=[d for d in self.devices.values() if d.ip==v.ip and d.elink_id==v.elink_id]
                        for d in matches:self.devices.pop(d.key,None)
                        self.devices[v.key]=v;self.show_devices()
                    else:self.network_status.setText("Ingen bekreftet E-Link på IP-adressen.")
                else:self.network_status.setText("Søk mislyktes: "+v)
                self.update_connection_bar()
                continue
            self.busy=False
            if k=="installed":self.progress.setValue(100);self.install_status.setText(f"Ferdig! E-Link {v[1]} installert på {v[0]}.")
            elif k=="usb_connected":
                self.session,self.session_port,hello=v
                self.usb_mode="configuration";self.port_missing_count=0;self.usb_error=False
                self.usb_status.setText(f'{hello["name"]} · {hello["chip"]} · v{hello["version"]}')
                if hello.get("web")==1:
                    try:
                        self.bridge=Bridge(self.session)
                        self.open_usb_web()
                    except Exception as e:
                        self.usb_status.setText("Webbro kunne ikke startes: "+str(e))
                else:
                    self.usb_status.setText(self.usb_status.text()+" · Oppdater E-Link-firmware for webgrensesnitt over USB.")
            elif k=="monitor_connected":
                self.session,self.session_port=v
                self.usb_mode="monitor";self.port_missing_count=0;self.usb_error=False
                self.usb_status.setText("Seriell monitor tilkoblet. Koble fra før USB-konfigurasjon.")
                self.monitor_toggle.setChecked(True)
            elif k=="catalog":
                self.releases=v;self.release_combo.clear();self.release_combo.addItems([f'{e["name"]} {e["version"]} ({e["chip"]})' for e in v])
            elif k=="manual_done":self.adv_log.appendPlainText("Operasjon fullført.")
            elif k=="error":
                text="Feil: "+v
                self.install_status.setText(text);self.usb_status.setText(text)
                self.adv_log.appendPlainText(text);self.install_log.appendPlainText(text)
                if self.stack.currentIndex()==0 and self.install_log.isHidden():self.toggle_details()
            self.update_controls()
            if k=="error" and self.stack.currentIndex()==5:self.monitor_status.setText(text)

    def closeEvent(self,event):
        if self.busy or self.library_page.busy:
            QMessageBox.information(self,"Operasjon pågår","Vent til operasjonen er ferdig.");event.ignore();return
        if self.session:self.disconnect_usb()
        # A stalled driver must not prevent the window from closing.
        event.accept()

if __name__=="__main__":
    set_windows_app_id()
    app=QApplication(sys.argv);app.setApplicationName("Elektra E-Link Manager");app.setApplicationVersion(VERSION)
    ico=app_icon()
    if not ico.isNull():app.setWindowIcon(ico)
    theme.apply(app);window=Window();window.show();sys.exit(app.exec())
