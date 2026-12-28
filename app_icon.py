"""E-Link Manager's application icon and stable Windows application identity."""
import logging
import sys
from pathlib import Path

from config import APP_ID

log = logging.getLogger(__name__)


def set_windows_app_id():
    """Call before constructing QApplication; keep existing shortcut identity."""
    if sys.platform != "win32":
        return
    import ctypes

    try:
        setter = ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID
        setter.argtypes = [ctypes.c_wchar_p]
        setter.restype = ctypes.c_long
        result = setter(APP_ID)
        if result < 0:
            log.warning("Could not set E-Link Manager AppUserModelID: 0x%08X",
                        result & 0xFFFFFFFF)
    except (AttributeError, OSError):
        log.warning("Could not set E-Link Manager AppUserModelID.", exc_info=True)


def icon_candidates():
    """Resolve independently of the process's working directory."""
    roots = []
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        roots.extend((exe_dir, exe_dir / "_internal"))
    if getattr(sys, "_MEIPASS", None):
        roots.append(Path(sys._MEIPASS))
    roots.append(Path(__file__).resolve().parent)
    return tuple(dict.fromkeys(root / "ELink.ico" for root in roots))


def icon_path():
    return next((p for p in icon_candidates() if p.is_file()), None)


def app_icon():
    """Return the original icon, with a visible link glyph as last resort."""
    from PySide6.QtGui import QIcon

    for path in icon_candidates():
        if path.is_file():
            icon = QIcon(str(path))
            if not icon.isNull() and not icon.pixmap(32, 32).isNull():
                return icon
    log.warning("ELink.ico not found or unreadable; using E-Link fallback icon.")
    from nav_icons import icon as nav_icon
    from palette import ACCENT
    return nav_icon("link", ACCENT, 64)
