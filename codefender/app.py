"""
CODEfender - desktopová aplikace (PySide6).

Chat s Kiro agentem `codefender`, který se řídí steering files
z `.kiro/steering/`. Uživatel může napsat/vložit kód jako text nebo
přiložit soubor a vybrat si model.

Aplikace neobsahuje žádnou logiku analýzy – tu provádí Kiro agent.
"""

from __future__ import annotations

import re
import sys
import threading
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, Qt, Signal, QTimer
from PySide6.QtGui import QIcon, QKeyEvent, QTextBlockFormat, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from .acp_client import (
    LOGIN_HINT,
    AcpClient,
    AcpError,
    KiroCliNotFoundError,
    PermissionOption,
    check_login,
    resource_block,
    text_block,
)
from .ui_theme import CHAT_DOCUMENT_CSS, QSS, ROLE_COLORS

# ─────────────────────────────────────────────────────────────
# Konstanty
# ─────────────────────────────────────────────────────────────

APP_TITLE = "CODEfender"
WORKSPACE = Path(__file__).resolve().parent.parent

MAX_FILE_BYTES = 1_000_000  # 1 MB – nad tím nemá smysl posílat do kontextu

CODE_FILE_FILTER = (
    "Kód (*.py *.php *.js *.jsx *.ts *.tsx *.cpp *.cc *.cxx *.c *.h *.hpp *.sql);;"
    "Všechny soubory (*)"
)

# Zpráva, když chybí kiro-cli
STREAM_THROTTLE_MS = 120

# Qt's setMarkdown() vytváří pro každý odstavec vlastní <p> blok se
# 6px marginem nahoře i dole (12px celkem mezi odstavci) - na 13px
# monospace fontu je to opticky téměř nerozeznatelné od žádné mezery.
# CSS stylesheet tento inline margin nepřebije (Qt ho vkládá přímo do
# atributu bloku), proto se musí nastavit programově přes QTextCursor
# až PO vykreslení markdownu.
PARAGRAPH_SPACING_PX = 14

_LIST_ITEM_RE = re.compile(r"^\s*([-*+]|\d+\.)\s")
_TABLE_ROW_RE = re.compile(r"^\s*\|")


def _normalize_prose_spacing(text: str) -> str:
    """
    Vloží chybějící prázdné řádky mezi souvislé prozaické řádky.

    Qt's `setMarkdown()` řídí se přesnou CommonMark syntaxí: jeden `\\n`
    je jen "soft break" a spojí dva řádky do jednoho odstavce bez mezery;
    až `\\n\\n` vytvoří nový odstavec. `output-format.md` počítá s tím,
    že mezi jednotlivými částmi (souhrn, řádky závažnosti, tabulka, otázka
    na konci) je prázdný řádek, ale model to při generování textu nemusí
    důsledně dodržet.

    Tabulky (`|...|`), seznamy (`- ...`, `1. ...`) a fenced code bloky
    (```) se nechávají beze zásahu, aby se nerozbila jejich struktura.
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
            continue  # už je (nebo bude) prázdný řádek, nic nedělej
        if _TABLE_ROW_RE.match(line) and _TABLE_ROW_RE.match(lines[i + 1]):
            continue  # sousední řádky tabulky musí zůstat bez mezery
        if _LIST_ITEM_RE.match(line) and _LIST_ITEM_RE.match(lines[i + 1]):
            continue  # sousední položky seznamu taky

        out_lines.append("")

    return "\n".join(out_lines)


def _widen_paragraph_spacing(browser: QTextBrowser, px: int = PARAGRAPH_SPACING_PX) -> None:
    """
    Zvětší mezeru mezi odstavci PO vykreslení markdownu.

    `QTextBrowser.setMarkdown()` vloží pro každý blok inline margin
    (`margin-top:6px; margin-bottom:6px`) přímo do vnitřního HTML, který
    má vyšší prioritu než `document().setDefaultStyleSheet()` - proto CSS
    "hr { margin }"-styl pravidla mezery mezi odstavci neovlivní. Jediný
    způsob, jak mezeru reálně zvětšit, je přepsat block format každého
    bloku programově přes `QTextCursor` (to inline margin přebije).

    Iteruje jen bloky na "top-level" dokumentu (`cursor.currentFrame()`
    je celý dokument) - bloky uvnitř tabulky (`<td>`) mají vlastní frame
    (`QTextTable` je typ `QTextFrame`), takže se přeskočí a mezery uvnitř
    buněk tabulky se nezvětší.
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
    `QPlainTextEdit`, kde Enter odesílá a Shift+Enter vloží nový řádek.

    `QShortcut` na Return/Enter zde nefunguje: `QPlainTextEdit` zpracovává
    editační klávesy (včetně Enter) už v `keyPressEvent` dřív, než se
    k němu dostane `QShortcut` s `WidgetShortcut` kontextem - klávesa se
    proto vždy vloží jako nový řádek a `QShortcut.activated` se nikdy
    nevystřelí. Řešení je přepsat `keyPressEvent` přímo.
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


class AcpBridge(QObject):
    """Přeposílá callbacky z ACP vláken do GUI vlákna přes signály."""

    textReceived = Signal(str)
    toolCall = Signal(str, str)
    turnEnded = Signal(str)
    permissionRequested = Signal(object, str, object)
    modelsChanged = Signal()
    logMessage = Signal(str)

    connectResult = Signal(bool, str)
    promptFinished = Signal(bool, str)
    modelApplied = Signal(bool, str)
    authWarning = Signal(str)


# ─────────────────────────────────────────────────────────────
# Hlavní okno
# ─────────────────────────────────────────────────────────────


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()

        self.setWindowTitle(APP_TITLE)
        self.resize(1080, 760)
        self.setMinimumSize(720, 520)

        self.bridge = AcpBridge()
        self.client = AcpClient(workspace=WORKSPACE)

        self._messages: list[tuple[str, str]] = []
        self._agent_buffer = ""
        self._streaming = False
        self._busy = False
        self._connected = False
        self._attached: list[tuple[Path, str]] = []
        self._suppress_model_signal = False
        self._logged_in = True

        self._render_timer = QTimer(self)
        self._render_timer.setSingleShot(True)
        self._render_timer.setInterval(STREAM_THROTTLE_MS)
        self._render_timer.timeout.connect(self._render)

        self._build_ui()
        self._wire_signals()
        self._wire_client_callbacks()

        self._set_status("Spouštím Kiro agenta…")
        self._start_connection()

    # ── UI ────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        root = QWidget(self)
        root.setObjectName("RootPanel")
        outer = QVBoxLayout(root)
        outer.setContentsMargins(18, 14, 18, 14)
        outer.setSpacing(10)

        # Hlavička
        header = QHBoxLayout()
        header.setSpacing(12)

        titles = QVBoxLayout()
        titles.setSpacing(0)
        title = QLabel("CODEfender")
        title.setObjectName("TitleLabel")
        subtitle = QLabel("Bezpečnostní analýza kódu · agent: Kiro")
        subtitle.setObjectName("SubtitleLabel")
        titles.addWidget(title)
        titles.addWidget(subtitle)
        header.addLayout(titles)

        header.addStretch(1)

        model_label = QLabel("Model:")
        model_label.setObjectName("FieldLabel")
        header.addWidget(model_label)

        self.model_combo = QComboBox()
        self.model_combo.setEnabled(False)
        self.model_combo.setToolTip("Model, kterým agent provede analýzu")
        header.addWidget(self.model_combo)

        self.status_label = QLabel("…")
        self.status_label.setObjectName("StatusLabel")
        header.addWidget(self.status_label)

        outer.addLayout(header)

        # Obrazovka terminálu
        self.screen = QTextBrowser()
        self.screen.setObjectName("Screen")
        self.screen.setOpenExternalLinks(True)
        self.screen.document().setDefaultStyleSheet(CHAT_DOCUMENT_CSS)
        outer.addWidget(self.screen, stretch=1)

        # Info o příloze
        self.attachment_label = QLabel("")
        self.attachment_label.setObjectName("FieldLabel")
        self.attachment_label.setVisible(False)
        outer.addWidget(self.attachment_label)

        # Vstup
        self.input = ChatInput()
        self.input.setObjectName("Input")
        self.input.setPlaceholderText(
            "Napiš nebo vlož kód (Ctrl+V) k analýze…    "
            "[Enter = odeslat text i přílohy, Shift+Enter = nový řádek]"
        )
        self.input.setFixedHeight(140)
        outer.addWidget(self.input)

        # Tlačítka
        buttons = QHBoxLayout()
        buttons.setSpacing(10)

        self.attach_button = QPushButton("PŘILOŽIT SOUBORY")
        self.attach_button.setObjectName("SecondaryButton")
        buttons.addWidget(self.attach_button)

        self.clear_attach_button = QPushButton("ODEBRAT PŘÍLOHU")
        self.clear_attach_button.setObjectName("SecondaryButton")
        self.clear_attach_button.setVisible(False)
        buttons.addWidget(self.clear_attach_button)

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
        self.cancel_button.clicked.connect(self._on_cancel)
        self.model_combo.currentIndexChanged.connect(self._on_model_changed)
        self.input.submitted.connect(self._on_send)

        self.bridge.textReceived.connect(self._on_text)
        self.bridge.toolCall.connect(self._on_tool_call)
        self.bridge.turnEnded.connect(self._on_turn_end)
        self.bridge.permissionRequested.connect(self._on_permission_request)
        self.bridge.modelsChanged.connect(self._refresh_models)
        self.bridge.logMessage.connect(self._on_log)
        self.bridge.connectResult.connect(self._on_connect_result)
        self.bridge.promptFinished.connect(self._on_prompt_finished)
        self.bridge.modelApplied.connect(self._on_model_applied)
        self.bridge.authWarning.connect(self._on_auth_warning)

    def _wire_client_callbacks(self) -> None:
        self.client.on_text = self.bridge.textReceived.emit
        self.client.on_tool_call = self.bridge.toolCall.emit
        self.client.on_turn_end = self.bridge.turnEnded.emit
        self.client.on_permission_request = (
            lambda rid, tool, opts: self.bridge.permissionRequested.emit(rid, tool, opts)
        )
        self.client.on_models_changed = self.bridge.modelsChanged.emit
        self.client.on_log = self.bridge.logMessage.emit

    # ── připojení k agentovi ──────────────────────────────────

    def _start_connection(self) -> None:
        def worker() -> None:
            # Bez přihlášení kiro-cli nedokáže volat model – ověř to dřív,
            # než uživatel pošle první prompt a dostane nejasnou chybu.
            logged_in, detail = check_login(self.client.cli_path)
            if not logged_in and self.client.cli_path:
                self.bridge.authWarning.emit(detail)

            try:
                self.client.start()
                self.client.initialize()
                self.client.new_session()
            except KiroCliNotFoundError as exc:
                self.bridge.connectResult.emit(False, str(exc))
                return
            except AcpError as exc:
                tail = self.client.stderr_tail()
                detail = f"{exc}"
                if tail:
                    detail += f"\n\nVýstup kiro-cli:\n{tail}"
                self.bridge.connectResult.emit(False, detail)
                return
            except Exception as exc:  # noqa: BLE001 - chceme to zobrazit uživateli
                self.bridge.connectResult.emit(False, f"Neočekávaná chyba: {exc}")
                return
            self.bridge.connectResult.emit(True, "")

        threading.Thread(target=worker, daemon=True).start()

    def _on_connect_result(self, ok: bool, message: str) -> None:
        if not ok:
            self._set_status("Nepřipojeno")
            self._append("error", f"**Agenta nelze spustit**\n\n```\n{message}\n```")
            self.send_button.setEnabled(False)
            self.input.setEnabled(False)
            self.attach_button.setEnabled(False)
            return

        self._connected = True
        self._set_status(self._idle_status())

        self._refresh_models()
        self._append("system", self._greeting())

        self.send_button.setEnabled(True)
        self.input.setFocus()

    def _on_auth_warning(self, detail: str) -> None:
        self._logged_in = False
        self._append(
            "error",
            f"**Kiro CLI není přihlášené** (`kiro-cli whoami` → {detail})\n\n"
            f"```\n{LOGIN_HINT}\n```",
        )
        self._set_status(self._idle_status())

    def _greeting(self) -> str:
        return (
            "🛡️  **CODEfender** – bezpečnostní analytik kódu\n\n"
            "Analyzuji předložený kód a hledám bezpečnostní slabiny, chyby v kódu "
            "a potenciální rizika. Nálezy seřadím podle závažnosti a ke každému "
            "popíšu způsob opravy.\n\n"
            "Vlož kód do chatu nebo přilož soubor k analýze.\n\n"
            "**Podporované jazyky:** Python, PHP, JavaScript, C++, SQL"
        )

    # ── modely ────────────────────────────────────────────────

    def _refresh_models(self) -> None:
        models = self.client.available_models()
        current = self.client.current_model()

        self._suppress_model_signal = True
        self.model_combo.clear()

        if not models:
            self.model_combo.addItem("výchozí model agenta", None)
            self.model_combo.setEnabled(False)
            self.model_combo.setToolTip(
                "Agent nenabídl seznam modelů – použije se model nastavený v Kiru."
            )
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

        def worker() -> None:
            try:
                self.client.set_model(model_id)
            except AcpError as exc:
                self.bridge.modelApplied.emit(False, str(exc))
                return
            self.bridge.modelApplied.emit(True, label)

        threading.Thread(target=worker, daemon=True).start()

    def _on_model_applied(self, ok: bool, message: str) -> None:
        self._set_busy(False)
        if ok:
            self._append("system", f"Model přepnut na **{message}**.")
        else:
            self._append("error", f"Model se nepodařilo přepnout: {message}")
            self._refresh_models()

    # ── příloha ───────────────────────────────────────────────

    def _on_attach(self) -> None:
        path_strs, _ = QFileDialog.getOpenFileNames(
            self,
            "Vyber soubory s kódem k analýze",
            str(WORKSPACE),
            CODE_FILE_FILTER,
        )
        if not path_strs:
            return

        skipped: list[str] = []
        already_attached = {p.name for p, _ in self._attached}

        for path_str in path_strs:
            path = Path(path_str)

            if path.name in already_attached:
                continue  # stejný soubor už je přiložený, přeskoč beze zprávy

            try:
                size = path.stat().st_size
            except OSError as exc:
                skipped.append(f"{path.name} (nelze načíst: {exc})")
                continue

            if size > MAX_FILE_BYTES:
                skipped.append(f"{path.name} (příliš velký, {size / 1024:.0f} kB)")
                continue

            try:
                content = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                skipped.append(f"{path.name} (není textový soubor UTF-8)")
                continue
            except OSError as exc:
                skipped.append(f"{path.name} (nelze načíst: {exc})")
                continue

            self._attached.append((path, content))
            already_attached.add(path.name)

        if skipped:
            QMessageBox.warning(
                self,
                APP_TITLE,
                "Některé soubory se nepodařilo přiložit:\n\n" + "\n".join(skipped),
            )

        self._update_attachment_label()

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
        if self._busy or not self._connected:
            return

        typed = self.input.toPlainText().strip()
        if not typed and not self._attached:
            return

        blocks = []
        transcript_parts = []

        if self._attached:
            if len(self._attached) == 1:
                default_instruction = (
                    f"Analyzuj přiložený soubor `{self._attached[0][0].name}` "
                    "a najdi bezpečnostní slabiny."
                )
            else:
                names = ", ".join(f"`{p.name}`" for p, _ in self._attached)
                default_instruction = (
                    f"Analyzuj přiložené soubory ({names}) a najdi bezpečnostní slabiny."
                )
            instruction = typed or default_instruction

            file_sections = "\n\n".join(
                f"Soubor k analýze: `{path.name}`\n\n```\n{content}\n```"
                for path, content in self._attached
            )
            blocks.append(text_block(f"{instruction}\n\n{file_sections}"))

            # `resource` blok posílej jen když ho agent umí přijmout
            if self.client.supports_embedded_context():
                for path, content in self._attached:
                    blocks.append(resource_block(path, content))

            transcript_parts.append(instruction)
            for path, content in self._attached:
                lines = content.count("\n") + 1
                transcript_parts.append(f"*📎 příloha: `{path.name}` ({lines} řádků)*")
        else:
            blocks.append(text_block(typed))
            transcript_parts.append(typed)

        self._append("user", "\n\n".join(transcript_parts))

        self.input.clear()
        self._clear_attachment()

        self._agent_buffer = ""
        self._streaming = True
        self._messages.append(("agent", ""))
        self._set_busy(True, "Analyzuji…")

        def worker() -> None:
            try:
                reason = self.client.prompt(blocks)
            except AcpError as exc:
                self.bridge.promptFinished.emit(False, str(exc))
                return
            except Exception as exc:  # noqa: BLE001
                self.bridge.promptFinished.emit(False, f"Neočekávaná chyba: {exc}")
                return
            self.bridge.promptFinished.emit(True, reason)

        threading.Thread(target=worker, daemon=True).start()

    def _on_prompt_finished(self, ok: bool, detail: str) -> None:
        self._streaming = False
        self._flush_agent_buffer()
        self._set_busy(False)

        if not ok:
            message = f"**Chyba při analýze**\n\n```\n{detail}\n```"
            # "Internal error" typicky znamená, že kiro-cli není přihlášené
            if not self._logged_in or "Internal error" in detail:
                message += f"\n\nPravděpodobná příčina:\n\n```\n{LOGIN_HINT}\n```"
            self._append("error", message)
            return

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
            self.client.cancel()
        except AcpError as exc:
            self._append("error", f"Přerušení selhalo: {exc}")
        else:
            self._set_status("Přerušuji…")

    # ── příjem od agenta ──────────────────────────────────────

    def _on_text(self, chunk: str) -> None:
        if not chunk:
            return
        self._agent_buffer += chunk
        if self._messages and self._messages[-1][0] == "agent":
            self._messages[-1] = ("agent", self._agent_buffer)
        else:
            self._messages.append(("agent", self._agent_buffer))
        if not self._render_timer.isActive():
            self._render_timer.start()

    def _flush_agent_buffer(self) -> None:
        if self._messages and self._messages[-1][0] == "agent" and not self._messages[-1][1]:
            self._messages.pop()
        self._render_timer.stop()
        self._render()

    def _on_tool_call(self, title: str, status: str) -> None:
        # Steering zakazuje uvádět interní proces v reportu – proto jen do stavové lišty
        if status in ("in_progress", "pending", ""):
            self._set_status(f"Nástroj: {title}")
        elif self._busy:
            self._set_status("Analyzuji…")

    def _on_turn_end(self, reason: str) -> None:
        self._streaming = False
        self._flush_agent_buffer()

    def _on_log(self, message: str) -> None:
        # Diagnostika jde na stderr aplikace, ne do chatu
        print(message, file=sys.stderr)

    def _on_permission_request(
        self, request_id: object, tool_name: str, options: object
    ) -> None:
        opts: list[PermissionOption] = list(options)  # type: ignore[arg-type]

        if not opts:
            self.client.respond_permission(request_id, None)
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

        self.client.respond_permission(request_id, chosen)

        if chosen is None:
            self._append("system", f"Spuštění nástroje `{tool_name}` bylo zamítnuto.")

    # ── vykreslení chatu ──────────────────────────────────────

    def _append(self, role: str, text: str) -> None:
        self._messages.append((role, text))
        self._render()

    def _render(self) -> None:
        scrollbar = self.screen.verticalScrollBar()
        at_bottom = scrollbar.value() >= scrollbar.maximum() - 24

        parts = []
        for role, text in self._messages:
            if not text:
                continue
            text = _normalize_prose_spacing(text)
            color = ROLE_COLORS.get(role, ROLE_COLORS["agent"])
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
        if not self._connected:
            return "Nepřipojeno"
        if not self._logged_in:
            return "Nepřihlášeno · spusť `kiro-cli login`"
        agent_name = self.client.agent_info.get("name", "kiro-cli")
        agent_version = self.client.agent_info.get("version", "")
        return f"Připojeno · {agent_name} {agent_version}".strip()

    def _set_status(self, text: str) -> None:
        self.status_label.setText(text)

    def _set_busy(self, busy: bool, status: str | None = None) -> None:
        self._busy = busy
        self.send_button.setEnabled(not busy and self._connected)
        self.attach_button.setEnabled(not busy and self._connected)
        self.cancel_button.setEnabled(busy)
        self.model_combo.setEnabled(
            not busy and self._connected and self.client.supports_model_switching()
        )
        self.input.setReadOnly(busy)

        if status:
            self._set_status(status)
        elif not busy:
            self._set_status(self._idle_status())

    # ── zavření ───────────────────────────────────────────────

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt API
        try:
            self.client.stop()
        except Exception:
            pass
        super().closeEvent(event)


# ─────────────────────────────────────────────────────────────
# Vstupní bod
# ─────────────────────────────────────────────────────────────


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_TITLE)
    app.setStyleSheet(QSS)

    window = MainWindow()
    window.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
