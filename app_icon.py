"""Windows application identity and optional user-supplied icon."""
import sys
from pathlib import Path
from config import APP_ID

def set_windows_app_id():
    if sys.platform=="win32":
        import ctypes
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except (AttributeError,OSError):
            pass

def icon_path():
    locations=[]
    if getattr(sys,"frozen",False):
        locations.append(Path(sys.executable).resolve().parent)
    if hasattr(sys,"_MEIPASS"):
        locations.append(Path(sys._MEIPASS))
    locations.append(Path(__file__).resolve().parent)
    for root in locations:
        path=root/"ELink.ico"
        if path.is_file():return path
    return None

def app_icon():
    from PySide6.QtGui import QIcon
    path=icon_path()
    return QIcon(str(path)) if path else QIcon()
