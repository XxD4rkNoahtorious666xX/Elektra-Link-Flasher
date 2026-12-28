"""Nedlastingsside i Manager; bruker samme Qt-palett som resten av programmet."""
from pathlib import Path
import threading
from PySide6.QtCore import QObject, Signal, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QFrame,QLabel,
    QPushButton,QComboBox,QListWidget,QListWidgetItem,QProgressBar,QFileDialog,QCheckBox)
from library_download import RELEASES_URL, fetch_releases, download_asset

class Events(QObject):
    loaded=Signal(object)
    error=Signal(str)
    progress=Signal(int,object)
    saved=Signal(object)

def text(value,style=""):
    w=QLabel(value);w.setWordWrap(True)
    if style:w.setObjectName(style)
    return w

class LibraryPage(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.busy=False;self.started=False;self.releases=[];self.shown=[]
        self.last_file=None
        self.events=Events(self)
        self.events.loaded.connect(self.loaded)
        self.events.error.connect(self.failed)
        self.events.progress.connect(self.progress)
        self.events.saved.connect(self.saved)
        layout=QVBoxLayout(self);layout.setContentsMargins(26,22,26,22);layout.setSpacing(14)
        layout.addWidget(text("Biblioteker","title"))
        layout.addWidget(text("Last ned E-Link til egne Python-, C++- og ESP32-prosjekter.","muted"))
        top=QFrame();top.setObjectName("card");box=QVBoxLayout(top);box.setContentsMargins(18,16,18,16)
        repo_line=QHBoxLayout()
        repo_line.addWidget(text("ELink-library","section"),1)
        self.github=QPushButton("Åpne GitHub");self.github.clicked.connect(lambda:QDesktopServices.openUrl(QUrl(RELEASES_URL)));repo_line.addWidget(self.github)
        box.addLayout(repo_line)
        opts=QHBoxLayout()
        self.version=QComboBox();self.version.setPlaceholderText("Velg versjon")
        self.version.currentIndexChanged.connect(self.populate)
        self.filter=QComboBox();self.filter.addItems(["Alle filer","Python (.whl)","C++ / kildekode"])
        self.filter.currentIndexChanged.connect(self.populate)
        self.refresh=QPushButton("Oppdater");self.refresh.clicked.connect(self.load)
        opts.addWidget(self.version,2);opts.addWidget(self.filter,1);opts.addWidget(self.refresh)
        box.addLayout(opts)
        self.pre=QCheckBox("Vis også forhåndsutgivelser");self.pre.toggled.connect(self.update_versions);box.addWidget(self.pre)
        layout.addWidget(top)
        self.files=QListWidget();self.files.currentRowChanged.connect(self.select_asset);layout.addWidget(self.files,1)
        self.details=text("Velg en fil fra utgivelsen.","muted");layout.addWidget(self.details)
        self.bar=QProgressBar();self.bar.setRange(0,100);self.bar.setValue(0);layout.addWidget(self.bar)
        self.status=text("Klar til å hente utgivelser.");layout.addWidget(self.status)
        actions=QHBoxLayout()
        self.open_folder=QPushButton("Åpne nedlastingsmappe");self.open_folder.clicked.connect(self.show_folder);self.open_folder.setEnabled(False)
        self.download=QPushButton("Last ned valgt fil");self.download.setObjectName("primary");self.download.clicked.connect(self.save)
        self.download.setEnabled(False);actions.addWidget(self.open_folder);actions.addStretch();actions.addWidget(self.download)
        layout.addLayout(actions)
        layout.addWidget(text("Filen lagres lokalt. Ingen automatisk installasjon eller endring av Python-miljøet. Velg wheel som passer din Python-versjon og plattform.","muted"))

    def activate(self):
        if not self.started:self.load()

    def enable(self):
        for w in (self.version,self.filter,self.refresh,self.pre,self.files):w.setEnabled(not self.busy)
        self.download.setEnabled(not self.busy and 0<=self.files.currentRow()<len(self.shown))

    def work(self,fn,signal):
        self.busy=True;self.enable()
        def run():
            try:signal.emit(fn())
            except Exception as e:self.events.error.emit(str(e))
        threading.Thread(target=run,daemon=True).start()

    def load(self,*_):
        if self.busy:return
        self.started=True;self.status.setText("Henter utgivelser fra GitHub …")
        self.bar.setRange(0,0)
        self.work(fetch_releases,self.events.loaded)

    def loaded(self,releases):
        self.busy=False;self.releases=releases;self.bar.setRange(0,100);self.bar.setValue(0)
        self.update_versions()
        if not releases:
            self.status.setText("Ingen publiserte Releases. Opprett en release i ELink-library først.")
        else:
            self.status.setText(f"{len(releases)} utgivelser hentet. Velg versjon og fil.")
        self.enable()

    def update_versions(self,*_):
        old=self.version.currentData()
        self.version.blockSignals(True);self.version.clear()
        for i,r in enumerate(self.releases):
            if r.prerelease and not self.pre.isChecked():continue
            self.version.addItem(r.tag+(" (pre-release)" if r.prerelease else ""),i)
        ix=self.version.findData(old)
        self.version.setCurrentIndex(ix if ix>=0 else (0 if self.version.count() else -1))
        self.version.blockSignals(False);self.populate()

    def populate(self,*_):
        self.files.clear();self.shown=[]
        idx=self.version.currentData()
        if idx is None:
            self.select_asset(-1);return
        for a in self.releases[idx].assets:
            category=self.filter.currentIndex()
            if category==1 and not a.name.lower().endswith(".whl"):continue
            if category==2 and a.name.lower().endswith(".whl"):continue
            self.shown.append(a)
            name=a.name+"   ·   "+a.kind
            if a.size is not None:name+=f"   ·   {a.size/1024:.0f} KB"
            item=QListWidgetItem(name);item.setToolTip(a.name);self.files.addItem(item)
        if self.shown:self.files.setCurrentRow(0)
        self.select_asset(self.files.currentRow())

    def select_asset(self,n):
        if 0<=n<len(self.shown):
            a=self.shown[n]
            self.details.setText(a.name+"\n"+("SHA-256 verifiseres ved nedlasting." if a.digest else "Ingen SHA-256 oppgitt av GitHub."))
        else:self.details.setText("Ingen filer i valgt kategori.")
        self.enable()

    def save(self,*_):
        n=self.files.currentRow()
        if self.busy or not 0<=n<len(self.shown):return
        a=self.shown[n]
        base=Path.home()/"Downloads"
        if not base.is_dir():base=Path.home()
        filename,_=QFileDialog.getSaveFileName(self,"Lagre E-Link-bibliotek",str(base/a.name))
        if not filename:return
        self.status.setText("Laster ned "+a.name+" …");self.bar.setRange(0,0)
        self.work(lambda:download_asset(a,filename,self.events.progress.emit),self.events.saved)

    def progress(self,current,total):
        if total:
            self.bar.setRange(0,100);self.bar.setValue(min(99,int(100*current/total)))
        else:self.bar.setRange(0,0)

    def saved(self,value):
        self.busy=False;path,verified=value;self.last_file=path
        self.bar.setRange(0,100);self.bar.setValue(100);self.open_folder.setEnabled(True)
        self.status.setText("Lagret: "+str(path)+(" · SHA-256 OK" if verified else " · ingen SHA-256 oppgitt"))
        self.enable()

    def failed(self,error):
        self.busy=False;self.bar.setRange(0,100);self.bar.setValue(0)
        self.status.setText("Feil: "+error);self.enable()

    def show_folder(self,*_):
        if self.last_file:QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.last_file.parent)))
