"""
Vzhled desktopové aplikace CODEfender.

Retro CRT terminál: béžový plastový rám monitoru (okraje okna),
černá obrazovka se zeleným monospace textem (chat).
"""

# Barevná paleta
CASE = "#e8dfc2"        # béžový case CRT monitoru
CASE_DARK = "#cfc4a0"   # tmavší béžová (panely)
BEZEL = "#5b5338"       # rám okolo obrazovky
SCREEN = "#0b0f0a"      # černá obrazovka
GREEN = "#33ff5b"       # fosforová zelená
GREEN_DIM = "#1c8a35"   # tmavší zelená (okraje, popisky)
GREEN_GLOW = "#7dffa0"  # světlá zelená (zvýraznění)
TEXT_CASE = "#3a331f"   # text na béžovém pozadí

MONO_FONT = "Consolas"
MONO_FALLBACK = ["Consolas", "Cascadia Mono", "Courier New", "monospace"]


QSS = f"""
/* ── Okno = béžový case CRT monitoru ───────────────────── */
QMainWindow, QWidget#RootPanel {{
    background-color: {CASE};
}}

QWidget {{
    color: {TEXT_CASE};
    font-family: "{MONO_FONT}", "Courier New", monospace;
    font-size: 13px;
}}

QLabel#TitleLabel {{
    color: {TEXT_CASE};
    font-size: 20px;
    font-weight: bold;
    letter-spacing: 2px;
    padding: 2px 0px;
}}

QLabel#SubtitleLabel {{
    color: #5c5334;
    font-size: 11px;
}}

QLabel#StatusLabel {{
    color: {TEXT_CASE};
    font-size: 11px;
    padding: 2px 6px;
    border: 1px solid {CASE_DARK};
    border-radius: 3px;
    background-color: {CASE_DARK};
}}

QLabel#FieldLabel {{
    color: {TEXT_CASE};
    font-size: 11px;
}}

/* ── Obrazovka terminálu (chat) ─────────────────────────── */
QTextBrowser#Screen {{
    background-color: {SCREEN};
    color: {GREEN};
    border: 6px solid {BEZEL};
    border-radius: 14px;
    padding: 16px;
    font-family: "{MONO_FONT}", "Courier New", monospace;
    font-size: 13px;
    selection-background-color: {GREEN_DIM};
    selection-color: {SCREEN};
}}

/* ── Vstupní pole ───────────────────────────────────────── */
QPlainTextEdit#Input {{
    background-color: {SCREEN};
    color: {GREEN};
    border: 2px solid {GREEN_DIM};
    border-radius: 8px;
    padding: 8px;
    font-family: "{MONO_FONT}", "Courier New", monospace;
    font-size: 13px;
    selection-background-color: {GREEN_DIM};
    selection-color: {SCREEN};
}}

QPlainTextEdit#Input:focus {{
    border: 2px solid {GREEN};
}}

/* ── Tlačítka ───────────────────────────────────────────── */
QPushButton {{
    background-color: {SCREEN};
    color: {GREEN};
    border: 2px solid {GREEN};
    border-radius: 6px;
    padding: 7px 16px;
    font-family: "{MONO_FONT}", "Courier New", monospace;
    font-size: 12px;
    font-weight: bold;
}}

QPushButton:hover {{
    background-color: {GREEN_DIM};
    color: {GREEN_GLOW};
}}

QPushButton:pressed {{
    background-color: {GREEN};
    color: {SCREEN};
}}

QPushButton:disabled {{
    background-color: #2a2a24;
    color: #6b7a6b;
    border: 2px solid #4a4a40;
}}

QPushButton#SecondaryButton {{
    border: 2px solid {GREEN_DIM};
    color: {GREEN_DIM};
}}

QPushButton#SecondaryButton:hover {{
    border: 2px solid {GREEN};
    color: {GREEN};
}}

/* ── Výběr modelu ───────────────────────────────────────── */
QComboBox {{
    background-color: {SCREEN};
    color: {GREEN};
    border: 2px solid {GREEN_DIM};
    border-radius: 6px;
    padding: 5px 10px;
    min-width: 220px;
    font-family: "{MONO_FONT}", "Courier New", monospace;
    font-size: 12px;
}}

QComboBox:hover {{
    border: 2px solid {GREEN};
}}

QComboBox:disabled {{
    color: #6b7a6b;
    border: 2px solid #4a4a40;
}}

QComboBox::drop-down {{
    border: none;
    width: 18px;
}}

QComboBox::down-arrow {{
    image: none;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 6px solid {GREEN};
    width: 0px;
    height: 0px;
    margin-right: 6px;
}}

QComboBox QAbstractItemView {{
    background-color: {SCREEN};
    color: {GREEN};
    border: 2px solid {GREEN_DIM};
    selection-background-color: {GREEN_DIM};
    selection-color: {GREEN_GLOW};
    outline: none;
    padding: 2px;
}}

/* ── Scrollbary ─────────────────────────────────────────── */
QScrollBar:vertical {{
    background-color: {SCREEN};
    width: 12px;
    margin: 0px;
    border-radius: 6px;
}}

QScrollBar::handle:vertical {{
    background-color: {GREEN_DIM};
    border-radius: 5px;
    min-height: 24px;
}}

QScrollBar::handle:vertical:hover {{
    background-color: {GREEN};
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}

QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: none;
}}

/* ── Dialogy ────────────────────────────────────────────── */
QMessageBox, QDialog {{
    background-color: {CASE};
}}

QMessageBox QLabel, QDialog QLabel {{
    color: {TEXT_CASE};
}}

QFileDialog {{
    background-color: {CASE};
}}
"""


# HTML styl pro obsah chatu (QTextBrowser renderuje HTML/Markdown)
#
# POZNÁMKA: Qt's setMarkdown() generuje inline styl přímo na <p>/<li> tazích
# (např. margin-top:6px), který má vyšší prioritu než tento stylesheet - custom
# margin pro tyto elementy zde proto NEMÁ žádný efekt (ověřeno testem). Mezery
# mezi odstavci řeší _normalize_prose_spacing() v app.py, ne CSS.
CHAT_DOCUMENT_CSS = f"""
body {{
    color: {GREEN};
    font-family: "{MONO_FONT}", "Courier New", monospace;
    font-size: 13px;
}}
h1, h2, h3, h4 {{
    color: {GREEN_GLOW};
    font-family: "{MONO_FONT}", "Courier New", monospace;
}}
a {{ color: {GREEN_GLOW}; }}
code, pre {{
    font-family: "{MONO_FONT}", "Courier New", monospace;
    color: {GREEN_GLOW};
    background-color: #101a12;
}}
table {{
    border-collapse: collapse;
    color: {GREEN};
}}
th, td {{
    border: 1px solid {GREEN_DIM};
    padding: 4px 8px;
}}
th {{ color: {GREEN_GLOW}; }}
hr {{ color: {GREEN_DIM}; }}
"""


# Barvy pro role zpráv v chatu
ROLE_COLORS = {
    "user": GREEN_GLOW,
    "agent": GREEN,
    "system": "#c8a24a",
    "error": "#ff6b5b",
    "tool": GREEN_DIM,
}
