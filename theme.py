"""Qt-stil; selve fargene defineres i palette.py."""
from PySide6.QtGui import QColor,QPalette,QFont
import palette as p
# Backwards-compatible names used in previous versions.
BG=p.BACKGROUND;PANEL=p.PANEL;FIELD=p.FIELD;BORDER=p.BORDER
TEXT=p.TEXT;MUTED=p.MUTED;ACCENT=p.ACCENT

def apply(app):
    app.setStyle("Fusion")
    font=QFont("Segoe UI");font.setPixelSize(13);app.setFont(font)
    pal=QPalette()
    for role,value in {
        QPalette.ColorRole.Window:p.BACKGROUND,
        QPalette.ColorRole.WindowText:p.TEXT,
        QPalette.ColorRole.Base:p.FIELD,
        QPalette.ColorRole.AlternateBase:p.PANEL,
        QPalette.ColorRole.Text:p.TEXT,
        QPalette.ColorRole.Button:p.FIELD,
        QPalette.ColorRole.ButtonText:p.TEXT,
        QPalette.ColorRole.Highlight:p.PRIMARY,
        QPalette.ColorRole.HighlightedText:p.ON_PRIMARY,
        QPalette.ColorRole.PlaceholderText:p.MUTED,
        QPalette.ColorRole.ToolTipBase:p.PANEL,
        QPalette.ColorRole.ToolTipText:p.TEXT,
        QPalette.ColorRole.Dark:p.BACKGROUND,
        QPalette.ColorRole.Mid:p.BORDER,
        QPalette.ColorRole.Light:p.BORDER,
    }.items():pal.setColor(role,QColor(value))
    app.setPalette(pal)
    app.setStyleSheet(f"""
    QWidget {{ background:{p.BACKGROUND}; color:{p.TEXT}; font-family:'Segoe UI'; font-size:13px; }}
    QFrame#sidebar {{ background:{p.PANEL}; border:1px solid {p.BORDER}; border-radius:9px; }}
    QFrame#sidebar QLabel, QFrame#sidebar QWidget#navContents {{ background:transparent; }}
    QScrollArea#navScroll, QWidget#navViewport, QWidget#navContents {{ background:transparent; border:0; }}
    QLabel#brandTitle {{ font-size:24px; font-weight:700; }}
    QLabel#brandSub {{ font-size:10px; font-weight:700; color:{p.MUTED}; }}
    QLabel#navGroup {{ font-size:10px; font-weight:700; color:{p.MUTED}; }}
    QLabel#navStatus {{ font-size:11px; color:{p.MUTED}; }}
    QFrame#navDivider {{ background:{p.BORDER}; max-height:1px; min-height:1px; border:0; }}
    QFrame#card {{ background:{p.PANEL}; border:1px solid {p.BORDER}; border-radius:12px; }}
    QFrame#card QLabel {{ background:transparent; }}
    QLabel#title {{ font-size:29px; font-weight:700; }}
    QLabel#section {{ font-size:17px; font-weight:600; }}
    QLabel#muted {{ color:{p.MUTED}; background:transparent; }}
    QPushButton {{ background:{p.FIELD}; border:1px solid {p.BORDER}; border-radius:7px; padding:9px 14px; font-weight:600; }}
    QPushButton:hover {{ background:{p.BUTTON_HOVER}; }}
    QPushButton:pressed {{ background:{p.BUTTON_PRESSED}; }}
    QPushButton:disabled {{ color:{p.DISABLED_TEXT}; background:{p.DISABLED_BG}; }}
    QPushButton#primary {{ background:{p.PRIMARY}; border-color:{p.PRIMARY}; color:{p.ON_PRIMARY}; }}
    QPushButton#primary:hover {{ background:{p.PRIMARY_HOVER}; }}
    QPushButton#primary:disabled {{ background:{p.DISABLED_PRIMARY}; color:{p.DISABLED_PRIMARY_TEXT}; border-color:{p.DISABLED_PRIMARY}; }}
    QPushButton#nav {{ text-align:left; background:{p.CANVAS}; color:{p.MUTED}; border:1px solid {p.CANVAS}; border-radius:6px; padding:8px 10px; font-weight:600; }}
    QPushButton#nav:checked {{ background:{p.NAV_BUTTON}; color:{p.TEXT}; border:1px solid {p.NAV_BORDER}; }}
    QPushButton#nav:hover:!checked {{ background:{p.NAV_HOVER}; }}
    QLineEdit,QComboBox,QSpinBox,QPlainTextEdit,QTableWidget {{
        background:{p.FIELD}; border:1px solid {p.BORDER}; border-radius:6px; padding:7px;
        selection-background-color:{p.PRIMARY}; }}
    QComboBox QAbstractItemView {{ background:{p.FIELD}; color:{p.TEXT}; selection-background-color:{p.PRIMARY}; }}
    QHeaderView::section {{ background:{p.FIELD}; color:{p.MUTED}; border:0; padding:8px; font-weight:600; }}
    QTableWidget {{ gridline-color:{p.BORDER}; }}
    QProgressBar {{ background:{p.FIELD}; border:0; border-radius:5px; min-height:10px; text-align:center; }}
    QProgressBar::chunk {{ background:{p.PRIMARY}; border-radius:5px; }}
    QCheckBox {{ spacing:7px; }}
    QTabWidget::pane {{ border:1px solid {p.BORDER}; }}
    QTabBar::tab {{ background:{p.FIELD}; padding:9px 16px; }}
    QTabBar::tab:selected {{ background:{p.PRIMARY}; }}
    QScrollArea {{ border:0; background:transparent; }}
    QScrollBar:vertical {{ width:9px; background:{p.CANVAS}; border:0; }}
    QScrollBar::handle:vertical {{ background:{p.BORDER}; border-radius:4px; min-height:22px; }}
    QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{ height:0; }}
    """)
