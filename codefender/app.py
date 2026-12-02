"""
CODEfender - desktopové GUI (PySide6).

Chatovací okno nad dvěma "AI backendy" (codefender/backend.py):

* Kiro (cloud) - agent `codefender` přes kiro-cli, analýzu řídí steering
  files v .kiro/steering/,
* Lokální (offline) - llama.cpp s lokálním modelem (codefender/local/),
  stejná znalostní báze, report skládá aplikace.

Uživatel napíše/vloží kód nebo přiloží soubor(y)/složku, vybere AI a model
a odešle. Nové slabiny, které Kiro agent navrhne blokem ```codefender-kb```,
zapisuje po potvrzení uživatelem aplikace (viz codefender/knowledge.py).
"""

from __future__ import annotations

import re
import sys
import threading
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, QSize, Qt, Signal, QTimer
from PySide6.QtGui import (
    QColor,
    QDragEnterEvent,
    QDropEvent,
    QGuiApplication,
    QIcon,
    QKeyEvent,
    QPainter,
    QPixmap,
    QResizeEvent,
    QTextBlockFormat,
    QTextCursor,
)
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QListView,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSlider,
    QSpinBox,
    QTextBrowser,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from . import __version__
from .account_dialog import AccountDialog
from .acp_client import (
    AcpError,
    KiroCliNotFoundError,
    PermissionOption,
    check_login,
    find_kiro_cli,
)
from .app_icon import app_icon
from .backend import (
    BACKEND_LABELS,
    KIRO,
    LOCAL,
    AnalysisRequest,
    AttachedFile,
    Backend,
    KiroBackend,
)
from .crt_overlay import CRTOverlay
from .knowledge import (
    AGENT_DB_NAME,
    LANGUAGE_LABELS,
    MAX_PROPOSALS_PER_REPLY,
    KbProposal,
    KbProposalError,
    append_agent_entry,
    parse_proposal,
    prepare_entry,
    split_kb_blocks,
)
from .local.backend import LocalBackend, LocalSetupRequired
from .local_dialog import LocalModelsDialog
from .paths import agent_workspace, browse_start_dir, prepare_agent_workspace, steering_dir
from .settings import load_settings, save_settings
from .ui_theme import (
    DEFAULT_FONT_PX,
    DEFAULT_THEME,
    MAX_FONT_PX,
    MIN_FONT_PX,
    THEMES,
    build_chat_css,
    build_qss,
    role_colors,
)

# ─────────────────────────────────────────────────────────────
# Konstanty
# ─────────────────────────────────────────────────────────────

APP_TITLE = "CODEfender"
# pracovní adresář kiro-cli s .kiro/ (ve vývoji repo, v .exe %LOCALAPPDATA%\CODEfender)
WORKSPACE = agent_workspace()

# Windows podle tohohle ID seskupuje okna na hlavním panelu a bere k nim ikonu
APP_USER_MODEL_ID = "CODEfender.Desktop"

MAX_FILE_BYTES = 1_000_000  # 1 MB - větší soubor nemá smysl cpát do kontextu

CODE_FILE_FILTER = (
    "Kód (*.py *.php *.js *.jsx *.ts *.tsx *.cpp *.cc *.cxx *.c *.h *.hpp *.sql);;"
    "Všechny soubory (*)"
)

# přípony, které při výběru složky rekurzivně nasosáme
CODE_FILE_EXTENSIONS = {
    ".py", ".php", ".js", ".jsx", ".ts", ".tsx",
    ".cpp", ".cc", ".cxx", ".c", ".h", ".hpp", ".sql"
}

# jak často překreslujeme streamovanou odpověď (jinak se GUI zadýchá)
STREAM_THROTTLE_MS = 120

# ASCII spinner - retro animovaný loader v status baru během analýzy
SPINNER_FRAMES = ("[|]", "[/]", "[-]", "[\\]")
SPINNER_INTERVAL_MS = 100

# vignette (zakřivení skla CRT) - síla 0-100 % v UI, mapuje se na 0-255 alpha
DEFAULT_VIGNETTE_PCT = 50

# setMarkdown() přidává na každý <p> inline margin 6px nahoře i dole. Na
# 13px monofontu to prakticky splývá s žádnou mezerou a CSS to nepřebije
# (inline styl má přednost). Musíme block formaty přepsat programově
# přes QTextCursor až po vykreslení - viz _widen_paragraph_spacing.
PARAGRAPH_SPACING_PX = 14

_LIST_ITEM_RE = re.compile(r"^\s*([-*+]|\d+\.)\s")
_TABLE_ROW_RE = re.compile(r"^\s*\|")


def _normalize_prose_spacing(text: str) -> str:
    """
    Dohodí chybějící prázdné řádky mezi odstavci.

    setMarkdown() bere CommonMark doslova - jedno \\n je jen "soft break"
    a slepí řádky do jednoho odstavce. Model občas produkuje sousední
    řádky bez prázdné mezery a report se vizuálně slepí. Tady se to
    proto dorovná, kromě tabulek, seznamů a code fenců (ty musí zůstat).
    """
    lines = text.split("\n")
    out_lines: list[str] = []
    in_code_fence = False

    for i, line in enumerate(lines):
        out_lines.append(line)

        if line.strip().startswith("```"):
            in_code_fence = not in_code_fence
            continue
        if in_code_fence:
            continue
        if i + 1 >= len(lines):
            continue

        current = line.strip()
        nxt = lines[i + 1].strip()

        if not current or not nxt:
            continue  # už tam prázdný řádek je
        if _TABLE_ROW_RE.match(line) and _TABLE_ROW_RE.match(lines[i + 1]):
            continue  # tabulku nerozbíjej
        if _LIST_ITEM_RE.match(line) and _LIST_ITEM_RE.match(lines[i + 1]):
            continue  # ani seznam

        out_lines.append("")

    return "\n".join(out_lines)


def _widen_paragraph_spacing(browser: QTextBrowser, px: int = PARAGRAPH_SPACING_PX) -> None:
    """
    Zvětší mezeru mezi odstavci po vykreslení markdownu.

    Musí to jít přes QTextCursor - inline margin, který Qt vloží do
    <p>/<li>, přebije jakýkoli CSS. Iteruje jen bloky v root framu,
    takže buňky tabulek zůstanou stejné (mají vlastní frame).
    """
    doc = browser.document()
    root_frame = doc.rootFrame()
    cursor = QTextCursor(doc)
    cursor.movePosition(QTextCursor.MoveOperation.Start)

    while True:
        if cursor.currentFrame() is root_frame:
            block_format = cursor.blockFormat()
            new_format = QTextBlockFormat(block_format)
            new_format.setTopMargin(0)
            new_format.setBottomMargin(px)
            cursor.setBlockFormat(new_format)

        if not cursor.movePosition(QTextCursor.MoveOperation.NextBlock):
            break


# ─────────────────────────────────────────────────────────────
# Vstupní pole s vlastním zpracováním Enter
# ─────────────────────────────────────────────────────────────


class ChatInput(QPlainTextEdit):
    """
    Chat pole: Enter odesílá, Shift+Enter vloží nový řádek.

    QShortcut(Return) tady nefunguje - QPlainTextEdit zprocesuje Enter už
    ve svém keyPressEvent dřív, než se dostane ke QShortcut. Řeší se to
    přepsáním keyPressEvent.
    """

    submitted = Signal()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt API
        is_enter = event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
        if is_enter and not (event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
            self.submitted.emit()
            event.accept()
            return
        super().keyPressEvent(event)


# ─────────────────────────────────────────────────────────────
# Most mezi ACP vlákny a Qt GUI
# ─────────────────────────────────────────────────────────────


def make_gear_icon(color: str, size: int = 24) -> QIcon:
    """
    Nakreslí ikonu ozubeného kola v dané barvě.

    Nepoužívá Unicode '⚙' záměrně - většina Windows fontů ho renderuje
    jako emoji s pevnou barvou (nedá se přebarvit CSS ani QPalette).
    Programově kreslený tvar barvu respektuje.
    """
    import math

    # kreslíme na 4x supersampled canvas pro hladké zuby, pak scale dolů
    scale = 4
    canvas = QPixmap(size * scale, size * scale)
    canvas.fill(Qt.GlobalColor.transparent)

    p = QPainter(canvas)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(color))

    s = size * scale
    cx = s / 2
    cy = s / 2
    body_r = s * 0.34         # tělo kola
    tooth_outer = s * 0.48    # špička zubu
    tooth_half_w = s * 0.075  # polovina šířky zubu
    hole_r = s * 0.13         # díra uprostřed
    n_teeth = 8

    # zuby - obdélníky vysunuté z těla kola, otočené kolem středu
    for i in range(n_teeth):
        angle = i * (360.0 / n_teeth)
        p.save()
        p.translate(cx, cy)
        p.rotate(angle)
        # zub jde od těla ven, ne od středu, aby nepřekrýval kolo dvojitě
        p.drawRoundedRect(
            QRectF(-tooth_half_w, -tooth_outer, tooth_half_w * 2, tooth_outer - body_r * 0.85),
            s * 0.015,
            s * 0.015,
        )
        p.restore()

    # tělo kola
    p.drawEllipse(QPointF(cx, cy), body_r, body_r)

    # díra uprostřed - vyřízne se pomocí clear composition
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
    p.drawEllipse(QPointF(cx, cy), hole_r, hole_r)

    p.end()

    # scale dolů se smooth transform - výsledná ikona má měkké okraje
    pixmap = canvas.scaled(
        size,
        size,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    return QIcon(pixmap)


class SettingsDialog(QDialog):
    """
    Popup s přizpůsobením vzhledu - barva CRT a velikost fontu.

    Změny se aplikují live přes signály na MainWindow, takže uživatel
    okamžitě vidí efekt bez potvrzení.
    """

    themeChanged = Signal(str)
    fontSizeChanged = Signal(int)
    vignetteChanged = Signal(int)

    def __init__(
        self,
        current_theme: str,
        current_font_px: int,
        current_vignette_pct: int,
        parent: QWidget,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Přizpůsobení")
        self.setModal(False)
        # bez systémových tlačítek maximalizovat/minimalizovat - jen zavřít
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)

        form = QFormLayout(self)
        form.setContentsMargins(16, 14, 16, 14)
        form.setSpacing(10)

        # barevná varianta
        self.theme_combo = QComboBox()
        for theme_id, theme in THEMES.items():
            self.theme_combo.addItem(theme.label, theme_id)
        idx = self.theme_combo.findData(current_theme)
        if idx >= 0:
            self.theme_combo.setCurrentIndex(idx)
        self.theme_combo.currentIndexChanged.connect(self._on_theme_index)
        form.addRow("Barva CRT:", self.theme_combo)

        # velikost fontu
        self.font_spin = QSpinBox()
        self.font_spin.setRange(MIN_FONT_PX, MAX_FONT_PX)
        self.font_spin.setValue(current_font_px)
        self.font_spin.setSuffix(" px")
        self.font_spin.valueChanged.connect(self.fontSizeChanged.emit)
        form.addRow("Velikost písma:", self.font_spin)

        # intenzita vignette (zakřivení skla CRT) - slider 0-100 %
        # + label vpravo se aktuální hodnotou pro čitelnost
        vignette_row = QHBoxLayout()
        vignette_row.setSpacing(8)
        self.vignette_slider = QSlider(Qt.Orientation.Horizontal)
        self.vignette_slider.setRange(0, 100)
        self.vignette_slider.setValue(current_vignette_pct)
        self.vignette_slider.setMinimumWidth(140)
        self.vignette_value_label = QLabel(f"{current_vignette_pct} %")
        self.vignette_value_label.setMinimumWidth(42)
        self.vignette_slider.valueChanged.connect(self._on_vignette_slider)
        vignette_row.addWidget(self.vignette_slider, stretch=1)
        vignette_row.addWidget(self.vignette_value_label)
        form.addRow("Zakřivení (vignette):", vignette_row)

        # zavřít
        close_button = QPushButton("ZAVŘÍT")
        close_button.setObjectName("SecondaryButton")
        close_button.clicked.connect(self.accept)
        form.addRow(close_button)

    def _on_vignette_slider(self, value: int) -> None:
        self.vignette_value_label.setText(f"{value} %")
        self.vignetteChanged.emit(value)

    def _on_theme_index(self, index: int) -> None:
        if index < 0:
            return
        theme_id = self.theme_combo.itemData(index)
        if theme_id:
            self.themeChanged.emit(theme_id)


class AcpBridge(QObject):
    """Signály - přehazují callbacky z vláken backendu (Kiro i lokální) do GUI vlákna."""

    textReceived = Signal(str)
    toolCall = Signal(str, str)
    statusChanged = Signal(str)
    turnEnded = Signal(str)
    permissionRequested = Signal(object, str, object)
    modelsChanged = Signal()
    creditsChanged = Signal()
    logMessage = Signal(str)

    # (číslo pokusu o připojení, úspěch, zpráva) - staré pokusy se ignorují
    connectResult = Signal(int, bool, str)
    # lokálnímu režimu chybí runtime nebo model: (pokus, zpráva)
    localSetupNeeded = Signal(int, str)
    promptFinished = Signal(bool, str)
    modelApplied = Signal(bool, str)
    # výsledek úvodní kontroly: chybí "cli" / "login", nebo je vše připravené
    setupNeeded = Signal(str)
    setupReady = Signal(str)


# ─────────────────────────────────────────────────────────────
# Hlavní okno
# ─────────────────────────────────────────────────────────────


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()

        self.setWindowTitle(APP_TITLE)
        self.resize(1080, 760)
        self.setMinimumSize(720, 520)
        self.setWindowIcon(app_icon())

        self.bridge = AcpBridge()
        self.settings = load_settings()
        # backend se při každém (znovu)připojení vytváří nový - viz _connect_agent/_connect_local
        self.backend: Backend = self._new_backend_placeholder()

        self._messages: list[tuple[str, str]] = []
        self._agent_buffer = ""
        self._agent_index = -1  # index rozepsané odpovědi v self._messages
        self._streaming = False
        self._busy = False
        self._connecting = False
        self._connected = False
        self._attached: list[tuple[Path, str]] = []
        self._suppress_model_signal = False
        self._suppress_backend_signal = False
        self._logged_in = True
        self._greeted = False
        self._connect_attempt = 0
        self._account_dialog: AccountDialog | None = None
        self._local_dialog: LocalModelsDialog | None = None

        self._render_timer = QTimer(self)
        self._render_timer.setSingleShot(True)
        self._render_timer.setInterval(STREAM_THROTTLE_MS)
        self._render_timer.timeout.connect(self._render)

        # vzhled - přizpůsobitelné přes Settings dialog
        self._theme_id = DEFAULT_THEME
        self._font_px = DEFAULT_FONT_PX
        self._vignette_pct = DEFAULT_VIGNETTE_PCT
        self._role_colors = role_colors(self._theme_id)
        self._settings_dialog: SettingsDialog | None = None

        # animovaný spinner v status baru během busy stavu
        self._spinner_frame = 0
        self._spinner_status = ""
        self._spinner_timer = QTimer(self)
        self._spinner_timer.setInterval(SPINNER_INTERVAL_MS)
        self._spinner_timer.timeout.connect(self._tick_spinner)

        self._build_ui()
        self._wire_signals()
        self._wire_backend_callbacks()

        # drag & drop souborů/složek přímo do okna
        self.setAcceptDrops(True)

        self._set_controls_enabled(False)
        self._apply_backend_ui()
        self._start_backend()

    def _new_backend_placeholder(self) -> Backend:
        """Nepřipojený backend podle nastavení - jen kvůli stavu UI do prvního připojení."""
        if self.settings.backend == LOCAL:
            return LocalBackend(steering_dir(), self.settings.local_model, self.settings.local_device)
        return KiroBackend(WORKSPACE)

    @property
    def _kind(self) -> str:
        return self.settings.backend

    # ── UI ────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        root = QWidget(self)
        root.setObjectName("RootPanel")
        outer = QVBoxLayout(root)
        outer.setContentsMargins(18, 14, 18, 14)
        outer.setSpacing(10)

        # hlavička okna - title, model dropdown, kredity, status, settings
        header = QHBoxLayout()
        header.setSpacing(12)

        titles = QVBoxLayout()
        titles.setSpacing(0)
        title = QLabel("CODEfender")
        title.setObjectName("TitleLabel")
        self.subtitle_label = QLabel("Bezpečnostní analýza kódu · agent: Kiro")
        self.subtitle_label.setObjectName("SubtitleLabel")
        titles.addWidget(title)
        titles.addWidget(self.subtitle_label)
        header.addLayout(titles)

        header.addStretch(1)

        # přepínač AI - Kiro v cloudu, nebo lokální model bez internetu
        backend_label = QLabel("AI:")
        backend_label.setObjectName("FieldLabel")
        header.addWidget(backend_label)

        self.backend_combo = QComboBox()
        for kind in (KIRO, LOCAL):
            self.backend_combo.addItem(BACKEND_LABELS[kind], kind)
        self.backend_combo.setItemData(
            0,
            "Agent Kiro v cloudu – nejpřesnější, potřebuje internet a účet Kiro",
            Qt.ItemDataRole.ToolTipRole,
        )
        self.backend_combo.setItemData(
            1,
            "Lokální model na tomhle počítači – funguje bez internetu, je méně spolehlivý",
            Qt.ItemDataRole.ToolTipRole,
        )
        self.backend_combo.setCurrentIndex(max(self.backend_combo.findData(self.settings.backend), 0))
        self.backend_combo.setToolTip("Kdo kód analyzuje")
        header.addWidget(self.backend_combo)

        model_label = QLabel("Model:")
        model_label.setObjectName("FieldLabel")
        header.addWidget(model_label)

        self.model_combo = QComboBox()
        self.model_combo.setEnabled(False)
        self.model_combo.setToolTip("Model, kterým agent provede analýzu")
        header.addWidget(self.model_combo)

        self.credits_label = QLabel("")
        self.credits_label.setObjectName("StatusLabel")
        self.credits_label.setToolTip(
            "Spotřebované kredity za tuto session.\n"
            "Kiro CLI neposkytuje zbývající zůstatek, jen spotřebu\n"
            "za jednotlivé odpovědi - tady se to průběžně sčítá."
        )
        self.credits_label.setVisible(False)
        header.addWidget(self.credits_label)

        self.status_label = QLabel("…")
        self.status_label.setObjectName("StatusLabel")
        header.addWidget(self.status_label)

        # instalace Kiro CLI + přihlášení bez terminálu
        self.account_button = QPushButton("ÚČET")
        self.account_button.setObjectName("SecondaryButton")
        self.account_button.setToolTip("Kiro CLI a přihlášení k účtu Kiro")
        header.addWidget(self.account_button)

        # settings tlačítko - programově kreslené ozubené kolo v barvě tématu
        self.settings_button = QPushButton()
        self.settings_button.setObjectName("IconButton")
        self.settings_button.setToolTip("Přizpůsobit vzhled (barva, velikost, zakřivení)")
        self.settings_button.setIconSize(QSize(20, 20))
        self.settings_button.setIcon(make_gear_icon(THEMES[self._theme_id].fg))
        header.addWidget(self.settings_button)

        outer.addLayout(header)

        # obrazovka terminálu s CRT efekty (chat s reportem)
        self.screen = QTextBrowser()
        self.screen.setObjectName("Screen")
        self.screen.setOpenExternalLinks(True)
        self.screen.document().setDefaultStyleSheet(
            build_chat_css(self._theme_id, self._font_px)
        )
        outer.addWidget(self.screen, stretch=1)

        # CRT overlay - vignette + scan lines přes celý screen widget.
        # Parent je screen (ne viewport) - jen tak overlay dosáhne na okraje
        # se zaoblenými rohy. Clip path uvnitř overlay ho ořízne podle tvaru.
        # Hodnoty border-width/radius musí souhlasit s QSS v ui_theme.py.
        self.crt_overlay = CRTOverlay(self.screen)
        self.crt_overlay.set_edge_color(THEMES[self._theme_id].screen_edge)
        self.crt_overlay.set_screen_shape(border_width=8, border_radius=26)
        self.crt_overlay.set_vignette_strength(round(self._vignette_pct * 255 / 100))
        self.crt_overlay.raise_()
        self.screen.installEventFilter(self)
        # počáteční geometrie - před prvním paintem
        self._update_overlay_geometry()

        # label s aktuálně přiloženým souborem (nebo počet)
        self.attachment_label = QLabel("")
        self.attachment_label.setObjectName("FieldLabel")
        self.attachment_label.setVisible(False)
        outer.addWidget(self.attachment_label)

        # vstupní pole - Enter posílá, Shift+Enter je nový řádek
        self.input = ChatInput()
        self.input.setObjectName("Input")
        self.input.setPlaceholderText(
            "Napiš nebo vlož kód (Ctrl+V) k analýze…    "
            "[Enter = odeslat text i přílohy, Shift+Enter = nový řádek]"
        )
        self.input.setFixedHeight(140)
        outer.addWidget(self.input)

        # spodní řada tlačítek - přílohy, export/copy, cancel, send
        buttons = QHBoxLayout()
        buttons.setSpacing(10)

        self.attach_button = QPushButton("PŘILOŽIT SOUBORY")
        self.attach_button.setObjectName("SecondaryButton")
        self.attach_button.setToolTip(
            "Přilož jednotlivé soubory nebo celou složku s kódem\n"
            "(taky jde přetáhnout myší přímo do okna)"
        )
        buttons.addWidget(self.attach_button)

        self.clear_attach_button = QPushButton("ODEBRAT PŘÍLOHU")
        self.clear_attach_button.setObjectName("SecondaryButton")
        self.clear_attach_button.setVisible(False)
        buttons.addWidget(self.clear_attach_button)

        self.copy_button = QPushButton("KOPÍROVAT")
        self.copy_button.setObjectName("SecondaryButton")
        self.copy_button.setToolTip("Zkopíruj poslední odpověď agenta do schránky")
        buttons.addWidget(self.copy_button)

        self.export_button = QPushButton("EXPORT")
        self.export_button.setObjectName("SecondaryButton")
        self.export_button.setToolTip("Ulož celý report do textového souboru")
        buttons.addWidget(self.export_button)

        buttons.addStretch(1)

        self.cancel_button = QPushButton("PŘERUŠIT")
        self.cancel_button.setObjectName("SecondaryButton")
        self.cancel_button.setEnabled(False)
        buttons.addWidget(self.cancel_button)

        self.send_button = QPushButton("ANALYZOVAT")
        self.send_button.setEnabled(False)
        buttons.addWidget(self.send_button)

        outer.addLayout(buttons)

        self.setCentralWidget(root)

    def _wire_signals(self) -> None:
        self.send_button.clicked.connect(self._on_send)
        self.attach_button.clicked.connect(self._on_attach)
        self.clear_attach_button.clicked.connect(self._clear_attachment)
        self.copy_button.clicked.connect(self._on_copy)
        self.export_button.clicked.connect(self._on_export)
        self.cancel_button.clicked.connect(self._on_cancel)
        self.model_combo.currentIndexChanged.connect(self._on_model_changed)
        self.backend_combo.currentIndexChanged.connect(self._on_backend_changed)
        self.settings_button.clicked.connect(self._open_settings)
        self.account_button.clicked.connect(self._on_account_button)
        self.input.submitted.connect(self._on_send)

        self.bridge.textReceived.connect(self._on_text)
        self.bridge.toolCall.connect(self._on_tool_call)
        self.bridge.statusChanged.connect(self._on_backend_status)
        self.bridge.turnEnded.connect(self._on_turn_end)
        self.bridge.permissionRequested.connect(self._on_permission_request)
        self.bridge.modelsChanged.connect(self._refresh_models)
        self.bridge.creditsChanged.connect(self._refresh_credits)
        self.bridge.logMessage.connect(self._on_log)
        self.bridge.connectResult.connect(self._on_connect_result)
        self.bridge.localSetupNeeded.connect(self._on_local_setup_needed)
        self.bridge.promptFinished.connect(self._on_prompt_finished)
        self.bridge.modelApplied.connect(self._on_model_applied)
        self.bridge.setupNeeded.connect(self._on_setup_needed)
        self.bridge.setupReady.connect(self._connect_agent)

    def _wire_backend_callbacks(self) -> None:
        backend = self.backend
        backend.on_text = self.bridge.textReceived.emit
        backend.on_tool_call = self.bridge.toolCall.emit
        backend.on_status = self.bridge.statusChanged.emit
        backend.on_turn_end = self.bridge.turnEnded.emit
        backend.on_permission_request = (
            lambda rid, tool, opts: self.bridge.permissionRequested.emit(rid, tool, opts)
        )
        backend.on_models_changed = self.bridge.modelsChanged.emit
        backend.on_credits_changed = self.bridge.creditsChanged.emit
        backend.on_log = self.bridge.logMessage.emit

    # ── volba AI ──────────────────────────────────────────────

    def _apply_backend_ui(self) -> None:
        """Popisky, které se liší podle zvoleného backendu."""
        local = self._kind == LOCAL
        self.subtitle_label.setText(
            "Bezpečnostní analýza kódu · offline" if local else "Bezpečnostní analýza kódu · agent: Kiro"
        )
        self.account_button.setText("MODELY" if local else "ÚČET")
        self.account_button.setToolTip(
            "Stažení runtime llama.cpp a lokálních modelů, volba grafiky/CPU"
            if local
            else "Kiro CLI a přihlášení k účtu Kiro"
        )
        self.model_combo.setToolTip(
            "Lokální model, kterým se kód analyzuje" if local else "Model, kterým agent provede analýzu"
        )
        if local:
            self.credits_label.setVisible(False)

    def _start_backend(self) -> None:
        if self._kind == LOCAL:
            self._connect_local()
        else:
            self._bootstrap()

    def _on_backend_changed(self, index: int) -> None:
        if self._suppress_backend_signal or index < 0:
            return
        kind = self.backend_combo.itemData(index)
        if kind == self._kind:
            return
        if self._busy:
            self._suppress_backend_signal = True
            self.backend_combo.setCurrentIndex(self.backend_combo.findData(self._kind))
            self._suppress_backend_signal = False
            self._set_status("Počkej, až doběhne analýza")
            return

        self.settings.backend = kind
        save_settings(self.settings)
        self._disconnect_agent()
        self._apply_backend_ui()
        self._append("system", f"Přepínám AI na **{BACKEND_LABELS[kind]}**…")
        self._start_backend()

    def _on_account_button(self) -> None:
        if self._kind == LOCAL:
            self._open_local_dialog(auto=False)
        else:
            self._open_account_dialog(auto_close=False)

    # ── připojení k agentovi ──────────────────────────────────

    def _set_controls_enabled(self, enabled: bool) -> None:
        """Vstup a odesílání jdou použít jen s připojeným agentem."""
        self.send_button.setEnabled(enabled)
        self.input.setEnabled(enabled)
        self.attach_button.setEnabled(enabled)

    def _bootstrap(self) -> None:
        """
        Úvodní kontrola: je kiro-cli nainstalované a přihlášené?

        Agenta spouštíme až s přihlášeným účtem - jinak by první analýza
        skončila nejasným "Internal error". Když něco chybí, provede
        uživatele dialog ÚČET.
        """
        self._set_status("Kontroluji Kiro CLI…", animated=True)

        def worker() -> None:
            cli_path = find_kiro_cli()
            if not cli_path:
                self.bridge.setupNeeded.emit("cli")
                return
            logged_in, _detail = check_login(cli_path)
            if not logged_in:
                self.bridge.setupNeeded.emit("login")
                return
            self.bridge.setupReady.emit(cli_path)

        threading.Thread(target=worker, daemon=True).start()

    def _on_setup_needed(self, missing: str) -> None:
        if self._kind != KIRO:
            return  # mezitím přepnuto na lokální model
        self._logged_in = False
        self._set_status(self._idle_status())
        if missing == "cli":
            text = (
                "**Kiro CLI zatím není nainstalované.** CODEfender přes něj komunikuje "
                "s AI modelem. V okně **ÚČET** ho nainstaluješ jedním kliknutím."
            )
        else:
            text = (
                "**Nejsi přihlášený ke Kiro.** V okně **ÚČET** se přihlásíš přes "
                "prohlížeč, terminál není potřeba."
            )
        self._append("system", text)
        self._open_account_dialog(auto_close=True)

    def _open_account_dialog(self, *, auto_close: bool) -> None:
        if self._busy:
            self._set_status("Počkej, až doběhne analýza")
            return
        if self._account_dialog is None:
            self._account_dialog = AccountDialog(self)
            self._account_dialog.finished.connect(self._on_account_dialog_closed)
        if self._account_dialog.isVisible():
            self._account_dialog.raise_()
            self._account_dialog.activateWindow()
            return
        self._account_dialog.open_dialog(auto_close=auto_close)

    def _on_account_dialog_closed(self, _result: int) -> None:
        dialog = self._account_dialog
        if dialog is None or self._kind != KIRO:
            return
        if dialog.is_ready():
            # po přihlášení / změně účtu je potřeba nový kiro-cli proces
            if dialog.changed or not self._connected:
                self._connect_agent(dialog.cli_path or "")
            return
        if dialog.changed:
            self._disconnect_agent()  # odhlášení
        self._logged_in = False
        self._set_status(self._idle_status())
        if not self._connected:
            self._append("system", "Bez přihlášení ke Kiro nejde analyzovat. Otevři **ÚČET**, až budeš chtít pokračovat.")

    def _disconnect_agent(self, *, stop: bool = True) -> Backend:
        """Odpojí aktuální backend. Vrací ho, aby šel zastavit i jinde (stop=False)."""
        self._connect_attempt += 1  # rozběhnutý pokus o připojení se zahodí
        self._connected = False
        self._connecting = False
        backend = self.backend
        if stop:
            # lokální server se může vypínat pár sekund - GUI na to nečeká
            threading.Thread(target=backend.stop, daemon=True).start()
        self._set_controls_enabled(False)
        self.model_combo.setEnabled(False)
        return backend

    def _connect_backend(self, backend: Backend, status: str) -> None:
        """Společný start backendu v pracovním vlákně (Kiro i lokální)."""
        # starý backend se zastaví ve vlákně před startem nového - dva modely
        # by se jinak na chvíli přetahovaly o paměť grafiky
        previous = self._disconnect_agent(stop=False)
        self.backend = backend
        self._wire_backend_callbacks()
        self._connecting = True
        self._set_status(status, animated=True)

        attempt = self._connect_attempt

        def worker() -> None:
            previous.stop()
            if attempt != self._connect_attempt:
                return
            try:
                backend.connect()
            except KiroCliNotFoundError as exc:
                self.bridge.connectResult.emit(attempt, False, str(exc))
                return
            except LocalSetupRequired as exc:
                self.bridge.localSetupNeeded.emit(attempt, str(exc))
                return
            except Exception as exc:  # noqa: BLE001 - AcpError, LocalModelError… - uživatel to musí vidět
                self.bridge.connectResult.emit(attempt, False, str(exc) or exc.__class__.__name__)
                return
            self.bridge.connectResult.emit(attempt, True, "")

        threading.Thread(target=worker, daemon=True).start()

    def _connect_agent(self, cli_path: str) -> None:
        """(Znovu) spustí `kiro-cli acp --agent codefender` a založí session."""
        if self._kind != KIRO:
            return  # mezitím přepnuto na lokální model
        self._logged_in = True
        self._connect_backend(KiroBackend(WORKSPACE, cli_path=cli_path or None), "Spouštím Kiro agenta…")

    def _connect_local(self) -> None:
        """Spustí llama.cpp server s vybraným lokálním modelem."""
        self._logged_in = True
        backend = LocalBackend(steering_dir(), self.settings.local_model, self.settings.local_device)
        self._connect_backend(backend, "Spouštím lokální model…")

    def _on_connect_result(self, attempt: int, ok: bool, message: str) -> None:
        if attempt != self._connect_attempt:
            return  # mezitím proběhlo odhlášení nebo nové připojení
        self._connecting = False
        if not ok:
            self._set_status("Nepřipojeno")
            what = "Lokální model nelze spustit" if self._kind == LOCAL else "Agenta nelze spustit"
            text = f"**{what}**\n\n```\n{message}\n```"
            if self._kind == LOCAL:
                text += "\n\nZkontroluj okno **MODELY** (zařízení zkus přepnout na „Jen procesor“), nebo přepni AI na Kiro."
            self._append("error", text)
            self._set_controls_enabled(False)
            return

        self._connected = True
        self._set_status(self._idle_status())

        if self._kind == LOCAL and self.backend.current_model():
            if self.settings.local_model != self.backend.current_model():
                self.settings.local_model = self.backend.current_model() or ""
                save_settings(self.settings)

        self._refresh_models()
        if self._greeted:
            if self._kind == LOCAL:
                self._append("system", f"Lokální model je připravený ({self.backend.status_text()}).")
            else:
                self._append("system", "Agent Kiro je připojený.")
        else:
            self._append("system", self._greeting())
            self._greeted = True

        self._set_controls_enabled(True)
        self.input.setFocus()

    def _on_local_setup_needed(self, attempt: int, message: str) -> None:
        if attempt != self._connect_attempt:
            return
        self._connecting = False
        self._set_status("Lokální model není připravený")
        self._append(
            "system",
            f"{message}\n\nV okně **MODELY** stáhneš runtime llama.cpp a model – jen jednou, "
            "pak lokální režim funguje bez internetu.",
        )
        self._open_local_dialog(auto=True)

    def _greeting(self) -> str:
        text = (
            "🛡️  **CODEfender** – bezpečnostní analytik kódu\n\n"
            "Analyzuji předložený kód a hledám bezpečnostní slabiny, chyby v kódu "
            "a potenciální rizika. Nálezy seřadím podle závažnosti a ke každému "
            "popíšu způsob opravy.\n\n"
            "Vlož kód do chatu nebo přilož soubor k analýze.\n\n"
            "**Podporované jazyky:** Python, PHP, JavaScript, C++, SQL"
        )
        if self._kind == LOCAL:
            text += (
                f"\n\n💻 Běžím v **lokálním režimu** ({self.backend.status_text()}) – bez internetu, "
                "ale méně spolehlivě než Kiro. Nálezy ber jako orientační."
            )
        return text

    # ── okno MODELY (lokální režim) ───────────────────────────

    def _open_local_dialog(self, *, auto: bool) -> None:
        if self._busy:
            self._set_status("Počkej, až doběhne analýza")
            return
        if self._local_dialog is None:
            self._local_dialog = LocalModelsDialog(self)
            self._local_dialog.finished.connect(self._on_local_dialog_closed)
        if self._local_dialog.isVisible():
            self._local_dialog.raise_()
            self._local_dialog.activateWindow()
            return
        active = self.backend.current_model() if (self._kind == LOCAL and self._connected) else ""
        self._local_dialog.open_dialog(self.settings.local_model, self.settings.local_device, active or "")

    def _on_local_dialog_closed(self, result: int) -> None:
        dialog = self._local_dialog
        if dialog is None or self._kind != LOCAL:
            return
        # i po ZAVŘÍT: když se v okně právě všechno stáhlo, není důvod nechat režim nepřipravený
        offline = not (self._connected or self._connecting)
        accepted = int(result) == QDialog.DialogCode.Accepted.value
        if dialog.is_ready() and (accepted or (dialog.changed and offline)):
            changed = (
                dialog.selected_model != self.settings.local_model
                or dialog.selected_device != self.settings.local_device
            )
            self.settings.local_model = dialog.selected_model
            self.settings.local_device = dialog.selected_device
            save_settings(self.settings)
            if changed or not (self._connected or self._connecting):
                self._connect_local()
            return
        if not (self._connected or self._connecting):
            self._append(
                "system",
                "Lokální model zatím není připravený. Otevři **MODELY**, nebo v hlavičce přepni AI na Kiro.",
            )

    # ── modely ────────────────────────────────────────────────

    def _refresh_models(self) -> None:
        models = self.backend.available_models()
        current = self.backend.current_model()

        self._suppress_model_signal = True
        self.model_combo.clear()

        if not models:
            self.model_combo.addItem("výchozí model agenta", None)
            self.model_combo.setEnabled(False)
            self.model_combo.setToolTip(
                "Agent nenabídl seznam modelů – použije se model nastavený v Kiru."
            )
        elif len(models) == 1 and self._kind == LOCAL:
            self.model_combo.addItem(models[0].name or models[0].id, models[0].id)
            self.model_combo.setEnabled(False)
            self.model_combo.setToolTip("Další lokální modely stáhneš v okně MODELY.")
        else:
            for model in models:
                label = model.name or model.id
                self.model_combo.addItem(label, model.id)
                if model.description:
                    self.model_combo.setItemData(
                        self.model_combo.count() - 1,
                        model.description,
                        Qt.ItemDataRole.ToolTipRole,
                    )
            self.model_combo.setEnabled(not self._busy)
            self.model_combo.setToolTip("Model, kterým agent provede analýzu")

            if current:
                index = self.model_combo.findData(current)
                if index >= 0:
                    self.model_combo.setCurrentIndex(index)

        self._suppress_model_signal = False

    def _on_model_changed(self, index: int) -> None:
        if self._suppress_model_signal or index < 0 or not self._connected:
            return
        model_id = self.model_combo.itemData(index)
        if not model_id:
            return

        label = self.model_combo.itemText(index)
        self._set_busy(True, f"Přepínám na {label}…")
        backend = self.backend

        def worker() -> None:
            try:
                backend.set_model(model_id)
            except Exception as exc:  # noqa: BLE001 - AcpError / LocalModelError
                self.bridge.modelApplied.emit(False, str(exc))
                return
            self.bridge.modelApplied.emit(True, label)

        threading.Thread(target=worker, daemon=True).start()

    # ── kredity ───────────────────────────────────────────────

    def _refresh_credits(self) -> None:
        if not self.backend.has_credits:
            return
        used = self.backend.credits_used
        unit = self.backend.credit_unit
        self.credits_label.setText(f"💳 {used:.2f} {unit}")
        self.credits_label.setVisible(True)

    def _on_model_applied(self, ok: bool, message: str) -> None:
        self._set_busy(False)
        if ok:
            if self._kind == LOCAL:
                self.settings.local_model = self.backend.current_model() or ""
                save_settings(self.settings)
            self._append("system", f"Model přepnut na **{message}**.")
        else:
            self._append("error", f"Model se nepodařilo přepnout: {message}")
            self._refresh_models()

    # ── příloha ───────────────────────────────────────────────

    def _on_attach(self) -> None:
        """
        File dialog - vybere jednotlivé soubory NEBO složku.

        Když padne na složku, rekurzivně z ní vytáhne všechny kódové
        soubory (viz CODE_FILE_EXTENSIONS).
        """
        dialog = QFileDialog(self, "Vyber soubory nebo složku s kódem", str(browse_start_dir()))
        dialog.setFileMode(QFileDialog.FileMode.ExistingFiles)
        dialog.setNameFilter(CODE_FILE_FILTER)
        # nutné pro naši úpravu vzhledu - nativní dialog ignoruje QSS
        dialog.setOption(QFileDialog.Option.DontUseNativeDialog, True)

        # aby dialog ladil s CRT terminál stylem - jinak by měl systémové barvy
        t = THEMES[self._theme_id]
        dialog.setStyleSheet(f"""
            QFileDialog {{
                background-color: {t.case};
            }}
            QFileDialog QWidget {{
                color: {t.fg};
                background-color: {t.screen};
            }}
            QFileDialog QTreeView, QFileDialog QListView {{
                background-color: {t.screen};
                color: {t.fg};
                border: 2px solid {t.fg_dim};
            }}
            QFileDialog QTreeView::item:selected, QFileDialog QListView::item:selected {{
                background-color: {t.fg_dim};
                color: {t.fg_glow};
            }}
            QFileDialog QLabel {{
                color: {t.fg};
            }}
            QFileDialog QLineEdit {{
                background-color: {t.screen};
                color: {t.fg};
                border: 2px solid {t.fg_dim};
                padding: 4px;
            }}
            QFileDialog QPushButton {{
                background-color: {t.screen};
                color: {t.fg};
                border: 2px solid {t.fg};
                padding: 5px 12px;
            }}
            QFileDialog QPushButton:hover {{
                background-color: {t.fg_dim};
                color: {t.fg_glow};
            }}
            QFileDialog QComboBox {{
                background-color: {t.screen};
                color: {t.fg};
                border: 2px solid {t.fg_dim};
            }}
            QFileDialog QHeaderView::section {{
                background-color: {t.screen};
                color: {t.fg_glow};
                border: 1px solid {t.fg_dim};
                padding: 3px;
            }}
        """)
        
        # Qt defaultně nedovolí vybrat složku v ExistingFiles režimu -
        # vyhrábneme si listView/treeView a povolíme extended selection,
        # takže uživatel může kliknout na adresář a otevřít ho jako výběr
        file_view = dialog.findChild(QListView, "listView")
        if file_view:
            file_view.setSelectionMode(QListView.SelectionMode.ExtendedSelection)
        tree_view = dialog.findChild(QTreeView, "treeView")
        if tree_view:
            tree_view.setSelectionMode(QTreeView.SelectionMode.ExtendedSelection)

        if not dialog.exec():
            return

        selected = dialog.selectedFiles()
        if not selected:
            return

        skipped: list[str] = []
        already_attached = {p.name for p, _ in self._attached}

        for selected_path in selected:
            path = Path(selected_path)
            if path.is_dir():
                self._attach_folder(path, already_attached, skipped)
            else:
                self._attach_single_file(path, already_attached, skipped)

        if skipped:
            QMessageBox.warning(
                self,
                APP_TITLE,
                "Některé soubory se nepodařilo přiložit:\n\n" + "\n".join(skipped[:20])
                + (f"\n... a {len(skipped) - 20} dalších" if len(skipped) > 20 else ""),
            )

        self._update_attachment_label()

    def _attach_single_file(
        self,
        path: Path,
        already_attached: set[str],
        skipped: list[str],
    ) -> None:
        """Načte soubor a přidá ho do příloh. Filtrujeme velikost a UTF-8."""
        if path.name in already_attached:
            return

        try:
            size = path.stat().st_size
        except OSError as exc:
            skipped.append(f"{path.name} (nelze načíst: {exc})")
            return

        if size > MAX_FILE_BYTES:
            skipped.append(f"{path.name} (příliš velký, {size / 1024:.0f} kB)")
            return

        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            # binárka nebo jiné kódování - do promptu nemá smysl posílat
            skipped.append(f"{path.name} (není textový soubor UTF-8)")
            return
        except OSError as exc:
            skipped.append(f"{path.name} (nelze načíst: {exc})")
            return

        self._attached.append((path, content))
        already_attached.add(path.name)

    def _attach_folder(
        self,
        folder: Path,
        already_attached: set[str],
        skipped: list[str],
    ) -> None:
        """Rekurzivně nasosá všechny kódové soubory ze složky."""
        if not folder.is_dir():
            return

        found_files = []
        for ext in CODE_FILE_EXTENSIONS:
            found_files.extend(folder.rglob(f"*{ext}"))

        if not found_files:
            skipped.append(f"{folder.name}/ (žádné kódové soubory)")
            return

        for file_path in sorted(found_files):
            self._attach_single_file(file_path, already_attached, skipped)

    def _update_attachment_label(self) -> None:
        if not self._attached:
            self.attachment_label.setVisible(False)
            self.attachment_label.clear()
            self.clear_attach_button.setVisible(False)
            return

        if len(self._attached) == 1:
            path, content = self._attached[0]
            lines = content.count("\n") + 1
            size_kb = len(content.encode("utf-8")) / 1024
            text = f"📎  Příloha: {path.name}   ({lines} řádků, {size_kb:.1f} kB)"
        else:
            names = ", ".join(path.name for path, _ in self._attached)
            text = f"📎  {len(self._attached)} přílohy: {names}"

        self.attachment_label.setText(text)
        self.attachment_label.setVisible(True)
        self.clear_attach_button.setVisible(True)

    def _clear_attachment(self) -> None:
        self._attached = []
        self._update_attachment_label()

    # ── odeslání ──────────────────────────────────────────────

    def _on_send(self) -> None:
        # ignore když je agent zaneprázdněný nebo offline
        if self._busy or not self._connected:
            return

        typed = self.input.toPlainText().strip()
        if not typed and not self._attached:
            return

        request = AnalysisRequest(
            text=typed,
            files=[AttachedFile(path.name, content, path) for path, content in self._attached],
        )
        transcript_parts = []
        if self._attached:
            transcript_parts.append(request.instruction)
            for path, content in self._attached:
                lines = content.count("\n") + 1
                transcript_parts.append(f"*📎 příloha: `{path.name}` ({lines} řádků)*")
        else:
            transcript_parts.append(typed)

        self._append("user", "\n\n".join(transcript_parts))

        self.input.clear()
        self._clear_attachment()

        # připrav placeholder pro streamovanou odpověď agenta
        self._agent_buffer = ""
        self._streaming = True
        self._messages.append(("agent", ""))
        self._agent_index = len(self._messages) - 1
        self._set_busy(True, "Analyzuji…")
        backend = self.backend

        def worker() -> None:
            try:
                reason = backend.analyze(request)
            except Exception as exc:  # noqa: BLE001 - AcpError, LocalModelError, … - uživatel to musí vidět
                self.bridge.promptFinished.emit(False, str(exc) or exc.__class__.__name__)
                return
            self.bridge.promptFinished.emit(True, reason)

        threading.Thread(target=worker, daemon=True).start()

    def _on_prompt_finished(self, ok: bool, detail: str) -> None:
        self._streaming = False
        self._flush_agent_buffer()
        self._set_busy(False)

        if not ok:
            message = f"**Chyba při analýze**\n\n```\n{detail}\n```"
            # "Internal error" bývá skoro vždycky vypršené přihlášení kiro-cli
            if self._kind == KIRO and (not self._logged_in or "Internal error" in detail):
                message += (
                    "\n\nPravděpodobně vypršelo přihlášení ke Kiro. "
                    "Klikni na **ÚČET** a přihlas se znovu."
                )
            self._append("error", message)
            return

        if self.backend.emits_kb_proposals:
            self._process_kb_proposals()

        if detail == "cancelled":
            self._append("system", "Analýza přerušena uživatelem.")
        elif detail == "refusal":
            self._append("system", "Agent odmítl v analýze pokračovat.")
        elif detail == "max_tokens":
            self._append(
                "system",
                "Dosažen limit tokenů – zkus soubor rozdělit na menší části.",
            )

        self.input.setFocus()

    def _on_cancel(self) -> None:
        if not self._busy:
            return
        try:
            self.backend.cancel()
        except AcpError as exc:
            self._append("error", f"Přerušení selhalo: {exc}")
        else:
            self._set_status("Přerušuji…")

    # ── příjem od agenta ──────────────────────────────────────

    def _visible_agent_text(self, *, streaming: bool) -> str:
        """Text odpovědi bez strojových bloků ```codefender-kb``` (ty zpracuje aplikace)."""
        if not self.backend.emits_kb_proposals:
            return self._agent_buffer
        return split_kb_blocks(self._agent_buffer, streaming=streaming)[0]

    def _set_agent_message(self, text: str) -> None:
        index = self._agent_index
        if 0 <= index < len(self._messages) and self._messages[index][0] == "agent":
            self._messages[index] = ("agent", text)
        else:
            self._messages.append(("agent", text))
            self._agent_index = len(self._messages) - 1

    def _on_text(self, chunk: str) -> None:
        """Streamovaný kousek textu od agenta - buferujeme a překreslíme s throttle."""
        if not chunk:
            return
        self._agent_buffer += chunk
        self._set_agent_message(self._visible_agent_text(streaming=True))
        # timer zabrání překreslení při každém chunk (GUI by se zadýchalo)
        if not self._render_timer.isActive():
            self._render_timer.start()

    def _flush_agent_buffer(self) -> None:
        index = self._agent_index
        if 0 <= index < len(self._messages) and self._messages[index][0] == "agent":
            text = self._visible_agent_text(streaming=False)
            if text:
                self._messages[index] = ("agent", text)
            else:
                self._messages.pop(index)
                self._agent_index = -1
        self._render_timer.stop()
        self._render()

    def _on_tool_call(self, title: str, status: str) -> None:
        # tool calls se do chatu nedávají (steering to zakazuje), jen do status baru
        if status in ("in_progress", "pending", ""):
            self._set_status(f"Nástroj: {title}")
        elif self._busy:
            self._set_status("Analyzuji…")

    def _on_backend_status(self, text: str) -> None:
        """Průběh od backendu (načítání modelu, analýza souboru…) - jen do status baru."""
        if text and (self._busy or self._connecting):
            self._set_status(text, animated=True)

    # ── nové slabiny navržené agentem ─────────────────────────

    def _process_kb_proposals(self) -> None:
        """
        Bloky ```codefender-kb``` z poslední odpovědi Kira: ověřit, nechat
        potvrdit uživatelem a zapsat do agent-vulnerabilities-db.md.
        """
        _clean, blocks = split_kb_blocks(self._agent_buffer)
        if not blocks:
            return
        folder = steering_dir()
        for raw in blocks[:MAX_PROPOSALS_PER_REPLY]:
            try:
                proposal = parse_proposal(raw)
            except KbProposalError as exc:
                self._append("system", f"Návrh nové slabiny od agenta nejde zapsat: {exc}.")
                continue
            number, duplicate = prepare_entry(folder, proposal)
            if duplicate is not None:
                where = "hlavní databázi" if duplicate.source == "main" else f"`{AGENT_DB_NAME}`"
                self._append(
                    "system",
                    f"Agent navrhl slabinu **{proposal.title}**, ta už je ale v {where} "
                    f"jako „{duplicate.title}“ – nic se nezapsalo.",
                )
                continue
            if not self._confirm_kb_proposal(proposal, number):
                self._append("system", f"Zápis slabiny **{proposal.title}** do `{AGENT_DB_NAME}` jsi odmítl.")
                continue
            try:
                written = append_agent_entry(folder, proposal)
            except KbProposalError as exc:
                self._append("error", f"Zápis do `{AGENT_DB_NAME}` selhal: {exc}")
                continue
            self._append("system", f"📝 Nová slabina zapsána do `{AGENT_DB_NAME}` ➟ {written.title}")
        if len(blocks) > MAX_PROPOSALS_PER_REPLY:
            self._append(
                "system",
                f"Agent poslal {len(blocks)} návrhů najednou – zpracoval jsem jen první {MAX_PROPOSALS_PER_REPLY}.",
            )

    def _confirm_kb_proposal(self, proposal: KbProposal, number: int) -> bool:
        """Uživatel musí zápis potvrdit - návrh mohl ovlivnit i text analyzovaného kódu."""
        box = QMessageBox(self)
        box.setWindowTitle(f"{APP_TITLE} – nová slabina")
        box.setIcon(QMessageBox.Icon.Question)
        box.setText(
            f"Agent našel slabinu, která ve znalostní bázi chybí. Zapsat ji do {AGENT_DB_NAME}?"
        )
        identify = "\n".join(f"• {item}" for item in proposal.identify)
        fix = "\n".join(f"• {item}" for item in proposal.fix)
        box.setInformativeText(
            f"{LANGUAGE_LABELS.get(proposal.language, proposal.language)} · {number}. {proposal.title}\n\n"
            f"Popis: {proposal.description}\n\n"
            f"Jak identifikovat:\n{identify}\n\n"
            f"Jak vyřešit:\n{fix}"
        )
        write_button = box.addButton("ZAPSAT", QMessageBox.ButtonRole.AcceptRole)
        skip_button = box.addButton("NEZAPISOVAT", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(write_button)
        box.setEscapeButton(skip_button)
        box.exec()
        return box.clickedButton() is write_button

    def _on_turn_end(self, reason: str) -> None:
        self._streaming = False
        self._flush_agent_buffer()

    def _on_log(self, message: str) -> None:
        # diagnostika ven ze stderr, ne do chatu
        print(message, file=sys.stderr)

    def _on_permission_request(
        self, request_id: object, tool_name: str, options: object
    ) -> None:
        """Agent chce spustit nástroj mimo whitelist - ptáme se uživatele."""
        opts: list[PermissionOption] = list(options)  # type: ignore[arg-type]

        if not opts:
            # nic k odsouhlasení - odmítni bez ptaní
            self.backend.respond_permission(request_id, None)
            return

        box = QMessageBox(self)
        box.setWindowTitle(f"{APP_TITLE} – povolení nástroje")
        box.setIcon(QMessageBox.Icon.Warning)
        box.setText("Agent žádá o povolení spustit nástroj:")
        box.setInformativeText(f"{tool_name}")

        button_map = {}
        for opt in opts:
            role = (
                QMessageBox.ButtonRole.RejectRole
                if opt.kind.startswith("reject")
                else QMessageBox.ButtonRole.AcceptRole
            )
            button = box.addButton(opt.name or opt.option_id, role)
            button_map[button] = opt.option_id

        box.exec()
        clicked = box.clickedButton()
        chosen = button_map.get(clicked)

        self.backend.respond_permission(request_id, chosen)

        if chosen is None:
            self._append("system", f"Spuštění nástroje `{tool_name}` bylo zamítnuto.")

    # ── vykreslení chatu ──────────────────────────────────────

    def _append(self, role: str, text: str) -> None:
        self._messages.append((role, text))
        self._render()

    def _render(self) -> None:
        # zapamatuj si, jestli je scroll dole - po překreslení tam vrátíme
        scrollbar = self.screen.verticalScrollBar()
        at_bottom = scrollbar.value() >= scrollbar.maximum() - 24

        parts = []
        for role, text in self._messages:
            if not text:
                continue
            text = _normalize_prose_spacing(text)
            color = self._role_colors.get(role, self._role_colors["agent"])
            if role == "user":
                parts.append(f'<span style="color:{color}">&gt; <b>TY</b></span>\n\n{text}')
            elif role == "agent":
                parts.append(f'<span style="color:{color}">&gt; <b>CODEFENDER</b></span>\n\n{text}')
            elif role == "error":
                parts.append(f'<span style="color:{color}">&gt; <b>CHYBA</b></span>\n\n{text}')
            else:
                parts.append(f'<span style="color:{color}">&gt; <b>SYSTÉM</b></span>\n\n{text}')

        self.screen.setMarkdown("\n\n---\n\n".join(parts))
        _widen_paragraph_spacing(self.screen)

        if at_bottom:
            self.screen.moveCursor(QTextCursor.MoveOperation.End)
            scrollbar.setValue(scrollbar.maximum())

    # ── stav ──────────────────────────────────────────────────

    def _idle_status(self) -> str:
        """Text stavu, když agent nic nedělá."""
        if self._kind == KIRO and not self._logged_in:
            return "Nepřihlášeno · klikni na ÚČET"
        if not self._connected:
            return "Nepřipojeno · klikni na MODELY" if self._kind == LOCAL else "Nepřipojeno"
        return self.backend.status_text()

    def _set_status(self, text: str, *, animated: bool = False) -> None:
        """Nastaví text status baru. `animated=True` přidá rotující ASCII spinner."""
        if animated:
            self._spinner_status = text
            self._spinner_frame = 0
            self.status_label.setText(f"{SPINNER_FRAMES[0]} {text}")
            if not self._spinner_timer.isActive():
                self._spinner_timer.start()
        else:
            self._spinner_status = ""
            if self._spinner_timer.isActive():
                self._spinner_timer.stop()
            self.status_label.setText(text)

    def _tick_spinner(self) -> None:
        """Posune spinner o rámeček dopředu."""
        if not self._spinner_status:
            self._spinner_timer.stop()
            return
        self._spinner_frame = (self._spinner_frame + 1) % len(SPINNER_FRAMES)
        frame = SPINNER_FRAMES[self._spinner_frame]
        self.status_label.setText(f"{frame} {self._spinner_status}")

    def _set_busy(self, busy: bool, status: str | None = None) -> None:
        self._busy = busy
        self.send_button.setEnabled(not busy and self._connected)
        self.attach_button.setEnabled(not busy and self._connected)
        self.cancel_button.setEnabled(busy)
        self.account_button.setEnabled(not busy)
        self.backend_combo.setEnabled(not busy)
        self.model_combo.setEnabled(
            not busy and self._connected and self.backend.supports_model_switching()
        )
        self.input.setReadOnly(busy)

        if status:
            # při busy status animujeme, jinak statický text
            self._set_status(status, animated=busy)
        elif not busy:
            self._set_status(self._idle_status())

    # ── settings / theme / font ───────────────────────────────

    def _open_settings(self) -> None:
        """Otevře popup s barvou a velikostí fontu. Změny se aplikují live."""
        # jeden dialog na okno - když už je otevřený, jen ho aktivuj
        if self._settings_dialog is not None and self._settings_dialog.isVisible():
            self._settings_dialog.raise_()
            self._settings_dialog.activateWindow()
            return

        dialog = SettingsDialog(
            self._theme_id,
            self._font_px,
            self._vignette_pct,
            self,
        )
        dialog.themeChanged.connect(self.apply_theme)
        dialog.fontSizeChanged.connect(self.apply_font_size)
        dialog.vignetteChanged.connect(self.apply_vignette_strength)
        dialog.finished.connect(lambda _: self._forget_settings_dialog())
        self._settings_dialog = dialog
        dialog.show()

    def _forget_settings_dialog(self) -> None:
        self._settings_dialog = None

    def _reapply_style(self) -> None:
        """Přenačte QSS + chat CSS pro aktuální theme a font, aktualizuje overlay + ikonu."""
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(build_qss(self._theme_id, self._font_px))
        self.screen.document().setDefaultStyleSheet(
            build_chat_css(self._theme_id, self._font_px)
        )
        self.crt_overlay.set_edge_color(THEMES[self._theme_id].screen_edge)
        # gear ikona v barvě tématu (fg) - musí se překreslit při každé změně
        self.settings_button.setIcon(make_gear_icon(THEMES[self._theme_id].fg))

    def apply_theme(self, theme_id: str) -> None:
        """Přepne barevnou paletu za běhu."""
        if theme_id not in THEMES or theme_id == self._theme_id:
            return
        self._theme_id = theme_id
        self._role_colors = role_colors(theme_id)
        self._reapply_style()
        # překreslit chat s novými barvami rolí
        self._render()

    def apply_font_size(self, font_px: int) -> None:
        """Nastaví velikost hlavního fontu (chat, input, kód, tlačítka)."""
        font_px = max(MIN_FONT_PX, min(MAX_FONT_PX, int(font_px)))
        if font_px == self._font_px:
            return
        self._font_px = font_px
        self._reapply_style()
        # chat musí přerenderovat, aby se změny v setDefaultStyleSheet projevily
        self._render()

    def apply_vignette_strength(self, percent: int) -> None:
        """Nastaví intenzitu zakřivení (vignette) v procentech 0-100."""
        percent = max(0, min(100, int(percent)))
        self._vignette_pct = percent
        # mapování 0-100 % → 0-255 alpha
        alpha = round(percent * 255 / 100)
        self.crt_overlay.set_vignette_strength(alpha)

    # ── copy / export ─────────────────────────────────────────

    def _on_copy(self) -> None:
        """Zkopíruje poslední odpověď agenta do systémové schránky."""
        last_agent = None
        for role, text in reversed(self._messages):
            if role == "agent" and text:
                last_agent = text
                break

        if not last_agent:
            self._set_status("Není co kopírovat", animated=False)
            return

        clipboard = QGuiApplication.clipboard()
        if clipboard is None:
            return
        clipboard.setText(last_agent)
        self._set_status("Zkopírováno do schránky", animated=False)

    def _on_export(self) -> None:
        """Uloží celou konverzaci do textového souboru."""
        if not self._messages:
            self._set_status("Není co exportovat", animated=False)
            return

        default_name = "codefender-report.txt"
        path_str, _ = QFileDialog.getSaveFileName(
            self,
            "Uložit report",
            str(browse_start_dir() / default_name),
            "Textový soubor (*.txt);;Markdown (*.md);;Všechny soubory (*)",
        )
        if not path_str:
            return

        path = Path(path_str)
        try:
            path.write_text(self._build_export_text(), encoding="utf-8")
        except OSError as exc:
            QMessageBox.warning(
                self,
                APP_TITLE,
                f"Nepodařilo se uložit report:\n\n{exc}",
            )
            return

        self._set_status(f"Uloženo: {path.name}", animated=False)

    def _build_export_text(self) -> str:
        """Serializuje self._messages do plain textu pro export."""
        from datetime import datetime

        header = (
            f"CODEfender - report analýzy\n"
            f"Vygenerováno: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"{'=' * 60}\n\n"
        )

        role_labels = {
            "user": "TY",
            "agent": "CODEFENDER",
            "system": "SYSTÉM",
            "error": "CHYBA",
            "tool": "NÁSTROJ",
        }

        parts = []
        for role, text in self._messages:
            if not text:
                continue
            label = role_labels.get(role, role.upper())
            parts.append(f"> {label}\n\n{text}\n")

        return header + ("\n" + "-" * 60 + "\n\n").join(parts)

    # ── drag & drop ───────────────────────────────────────────

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802 - Qt API
        # akceptuj jen když je v datech seznam file:// URL
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802 - Qt API
        urls = event.mimeData().urls()
        if not urls:
            event.ignore()
            return

        skipped: list[str] = []
        already_attached = {p.name for p, _ in self._attached}

        for url in urls:
            if not url.isLocalFile():
                continue
            path = Path(url.toLocalFile())
            if path.is_dir():
                self._attach_folder(path, already_attached, skipped)
            else:
                self._attach_single_file(path, already_attached, skipped)

        if skipped:
            QMessageBox.warning(
                self,
                APP_TITLE,
                "Některé soubory se nepodařilo přiložit:\n\n"
                + "\n".join(skipped[:20])
                + (f"\n... a {len(skipped) - 20} dalších" if len(skipped) > 20 else ""),
            )

        self._update_attachment_label()
        event.acceptProposedAction()

    # ── overlay geometry (CRT curvature + scan lines) ─────────

    def _update_overlay_geometry(self) -> None:
        """Roztáhne CRT overlay přes celou plochu screen widgetu."""
        # rect() vrací (0, 0, w, h) - overlay je child screen, tohle je
        # jeho lokální souřadnicový systém. Clip path uvnitř overlay
        # ho ořízne podle border-radius.
        self.crt_overlay.setGeometry(self.screen.rect())
        self.crt_overlay.raise_()

    def eventFilter(self, obj, event) -> bool:  # noqa: N802 - Qt API
        # resize screen widgetu = musíme přeroztáhnout overlay
        if obj is self.screen and event.type() == QEvent.Type.Resize:
            self._update_overlay_geometry()
        return super().eventFilter(obj, event)

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        # při prvním zobrazení okna už viewport má správnou velikost,
        # ale event filter už resize event nepřijme (proběhl dřív)
        super().showEvent(event)
        self._update_overlay_geometry()

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt API
        # pojistka - kdyby viewport resize neproběhl, tak nás zachrání okno
        super().resizeEvent(event)
        self._update_overlay_geometry()

    # ── zavření ───────────────────────────────────────────────

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt API
        if self._account_dialog is not None:
            self._account_dialog.shutdown()
        if self._local_dialog is not None:
            self._local_dialog.shutdown()
        # lokální server končí s aplikací (pojistkou je Job Object, viz local/server.py)
        self._connect_attempt += 1
        try:
            self.backend.stop()
        except Exception:  # noqa: BLE001 - zavírání nesmí selhat
            pass
        super().closeEvent(event)


# ─────────────────────────────────────────────────────────────
# Vstupní bod
# ─────────────────────────────────────────────────────────────


def _set_windows_app_id() -> None:
    """Vlastní AppUserModelID - jinak by se okno na hlavním panelu tvářilo jako python.exe."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except Exception:  # noqa: BLE001 - jen kosmetika, nesmí zabránit startu
        pass


def main() -> int:
    _set_windows_app_id()
    app = QApplication(sys.argv)
    app.setApplicationName(APP_TITLE)
    app.setApplicationVersion(__version__)
    app.setStyleSheet(build_qss(DEFAULT_THEME))
    app.setWindowIcon(app_icon())

    # v .exe verzi se konfigurace agenta kopíruje do %LOCALAPPDATA%\CODEfender
    try:
        prepare_agent_workspace()
    except OSError as exc:
        QMessageBox.critical(
            None,
            APP_TITLE,
            f"Nepodařilo se připravit pracovní složku agenta:\n\n{exc}",
        )
        return 1

    window = MainWindow()
    window.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
