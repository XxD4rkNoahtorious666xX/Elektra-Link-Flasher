"""Embedded browser restricted to the selected E-Link origin."""
from PySide6.QtCore import QUrl
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QInputDialog, QLineEdit

class DevicePage(QWebEnginePage):
    def __init__(self, profile, parent):
        super().__init__(profile, parent)
        self.origin = None
        self.authenticationRequired.connect(self.authenticate)
        settings = self.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, False)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False)
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanOpenWindows, False)

    @staticmethod
    def origin_of(url):
        return url.scheme(), url.host(), url.port(80)

    def acceptNavigationRequest(self, url, kind, main_frame):
        return url == QUrl("about:blank") or self.origin_of(url) == self.origin

    def createWindow(self, _kind):
        return None

    def authenticate(self, url, authenticator):
        if self.origin_of(url) != self.origin:
            return
        password, ok = QInputDialog.getText(self.parent(),
                                            "E-Link · Admin", "Adminpassord:",
                                            QLineEdit.EchoMode.Password)
        if ok:
            authenticator.setUser("admin")
            authenticator.setPassword(password)

class DeviceView(QWebEngineView):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.profile = QWebEngineProfile(self)  # Off-the-record: no persistent passwords/cache.
        self.device_page = DevicePage(self.profile, self)
        self.setPage(self.device_page)

    def open_device(self, address):
        url = QUrl(address)
        if url.scheme() != "http" or not url.host():
            raise ValueError("Ugyldig E-Link-adresse.")
        self.device_page.origin = self.device_page.origin_of(url)
        self.setUrl(url)

    def clear_device(self):
        self.stop()
        self.device_page.origin = None
        self.setUrl(QUrl("about:blank"))
