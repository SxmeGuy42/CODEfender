"""
Dialog ÚČET - instalace Kiro CLI a přihlášení k účtu Kiro bez terminálu.

Blokující práce (síť, msiexec, kiro-cli) běží v pracovních vláknech a do GUI
se vrací přes signály. Qt je mezi vlákny doručí jako queued connection, takže
se sloty volají vždy v GUI vlákně.
"""

from __future__ import annotations

import threading

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .kiro_setup import (
    LOGIN_CODE_METHODS,
    MANUAL_INSTALL_COMMAND,
    LoginSession,
    SetupError,
    SetupState,
    detect_state,
    install_kiro_cli,
    logout,
)

_MB = 1024 * 1024

_INSTALL_HINT = (
    "Stáhne se oficiální instalátor z kiro.dev (asi 350 MB) a před instalací "
    "se ověří jeho kontrolní součet SHA-256. Administrátorská práva nejsou potřeba."
)
_ACCOUNT_HINT = (
    "Nemáš účet? Založíš si ho zdarma přímo na přihlašovací stránce "
    "(GitHub, Google nebo AWS Builder ID)."
)


def _hint_label(text: str = "") -> QLabel:
    label = QLabel(text)
    label.setObjectName("HintLabel")
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return label


def _state_label() -> QLabel:
    label = QLabel("…")
    label.setObjectName("StateLabel")
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return label


class AccountDialog(QDialog):
    """Průvodce: 1) nainstalovat Kiro CLI, 2) přihlásit se. Okno se dá otevřít kdykoli přes ÚČET."""

    _stateDetected = Signal(object)  # SetupState
    _installStage = Signal(str)
    _installProgress = Signal(int, str)
    _installFinished = Signal(bool, str)
    _loginOutput = Signal(str)
    _loginCode = Signal(str)
    _loginFinished = Signal(bool, str)
    _logoutFinished = Signal(bool, str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("CODEfender – účet Kiro")
        self.setModal(True)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setMinimumWidth(620)

        self.state = SetupState(None, "", False, "")
        # True, když v otevřeném okně proběhla instalace, přihlášení nebo odhlášení
        self.changed = False

        self._auto_close = False
        self._checking = False
        self._installing = False
        self._download_phase = False
        self._install_cancel = threading.Event()
        self._login: LoginSession | None = None
        self._login_active = False
        self._logging_out = False
        self._cli_message: str | None = None
        self._login_message: str | None = None

        self._build_ui()
        self._wire()

    # ── veřejné API ───────────────────────────────────────────

    @property
    def cli_path(self) -> str | None:
        return self.state.cli_path

    def is_ready(self) -> bool:
        return self.state.ready

    def open_dialog(self, *, auto_close: bool) -> None:
        """Otevře okno a načte aktuální stav. auto_close = zavřít se, jakmile je vše hotové."""
        self._auto_close = auto_close
        self.changed = False
        self._cli_message = None
        self._login_message = None
        self._refresh()
        self.open()

    def shutdown(self) -> None:
        """Ukončí práci na pozadí (při zavírání aplikace)."""
        self._install_cancel.set()
        if self._login is not None:
            self._login.cancel()

    # ── UI ────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 16, 22, 16)
        layout.setSpacing(8)

        title = QLabel("Účet Kiro")
        title.setObjectName("TitleLabel")
        layout.addWidget(title)
        layout.addWidget(
            _hint_label(
                "CODEfender analyzuje kód přes Kiro CLI. Tady ho nainstaluješ a přihlásíš "
                "se ke svému účtu Kiro – terminál není potřeba."
            )
        )

        # 1 · Kiro CLI
        cli_title = QLabel("1 · KIRO CLI")
        cli_title.setObjectName("SectionLabel")
        layout.addWidget(cli_title)

        self.cli_state = _state_label()
        layout.addWidget(self.cli_state)

        install_row = QHBoxLayout()
        self.install_button = QPushButton("NAINSTALOVAT KIRO CLI")
        self.install_cancel_button = QPushButton("ZRUŠIT STAHOVÁNÍ")
        self.install_cancel_button.setObjectName("SecondaryButton")
        install_row.addWidget(self.install_button)
        install_row.addWidget(self.install_cancel_button)
        install_row.addStretch(1)
        layout.addLayout(install_row)

        self.install_progress = QProgressBar()
        self.install_progress.setRange(0, 100)
        layout.addWidget(self.install_progress)

        self.cli_note = _hint_label()
        layout.addWidget(self.cli_note)

        # 2 · Přihlášení
        login_title = QLabel("2 · PŘIHLÁŠENÍ")
        login_title.setObjectName("SectionLabel")
        layout.addWidget(login_title)

        self.login_state = _state_label()
        layout.addWidget(self.login_state)

        login_row = QHBoxLayout()
        self.login_button = QPushButton("PŘIHLÁSIT SE V PROHLÍŽEČI")
        self.login_button.setToolTip("Otevře přihlašovací stránku Kiro ve výchozím prohlížeči")
        self.login_cancel_button = QPushButton("ZRUŠIT PŘIHLAŠOVÁNÍ")
        self.login_cancel_button.setObjectName("SecondaryButton")
        self.logout_button = QPushButton("ODHLÁSIT")
        self.logout_button.setObjectName("SecondaryButton")
        login_row.addWidget(self.login_button)
        login_row.addWidget(self.login_cancel_button)
        login_row.addWidget(self.logout_button)
        login_row.addStretch(1)
        layout.addLayout(login_row)

        # záložní cesta - když se prohlížeč nedokáže vrátit do aplikace
        self.code_row = QWidget()
        code_outer = QVBoxLayout(self.code_row)
        code_outer.setContentsMargins(0, 2, 0, 0)
        code_outer.setSpacing(4)
        code_outer.addWidget(_hint_label("Prohlížeč se nevrátí do aplikace? Přihlas se jednorázovým kódem:"))
        code_layout = QHBoxLayout()
        self.code_method = QComboBox()
        for key, (label, _args) in LOGIN_CODE_METHODS.items():
            self.code_method.addItem(label, key)
        self.code_method.setMinimumWidth(190)
        code_layout.addWidget(self.code_method)
        self.code_login_button = QPushButton("PŘIHLÁSIT KÓDEM")
        self.code_login_button.setObjectName("SecondaryButton")
        code_layout.addWidget(self.code_login_button)
        code_layout.addStretch(1)
        code_outer.addLayout(code_layout)
        layout.addWidget(self.code_row)

        self.device_box = QWidget()
        device_outer = QVBoxLayout(self.device_box)
        device_outer.setContentsMargins(0, 4, 0, 4)
        device_outer.setSpacing(4)
        device_outer.addWidget(QLabel("Potvrď v prohlížeči tento kód:"))
        device_row = QHBoxLayout()
        self.device_code = QLabel("")
        self.device_code.setObjectName("DeviceCodeLabel")
        self.device_code.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.device_code.setMinimumHeight(52)  # velké písmo z QSS se jinak může oříznout
        self.device_code.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        device_row.addWidget(self.device_code)
        self.copy_code_button = QPushButton("KOPÍROVAT")
        self.copy_code_button.setObjectName("SecondaryButton")
        device_row.addWidget(self.copy_code_button)
        device_row.addStretch(1)
        device_outer.addLayout(device_row)
        layout.addWidget(self.device_box)

        self.login_note = _hint_label()
        layout.addWidget(self.login_note)

        layout.addSpacing(6)
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        self.close_button = QPushButton("ZAVŘÍT")
        self.close_button.setObjectName("SecondaryButton")
        self.continue_button = QPushButton("POKRAČOVAT")
        bottom.addWidget(self.close_button)
        bottom.addWidget(self.continue_button)
        layout.addLayout(bottom)

    def _wire(self) -> None:
        self.install_button.clicked.connect(self._start_install)
        self.install_cancel_button.clicked.connect(self._cancel_install)
        self.login_button.clicked.connect(lambda: self._start_login([]))
        self.code_login_button.clicked.connect(self._start_code_login)
        self.login_cancel_button.clicked.connect(self._cancel_login)
        self.logout_button.clicked.connect(self._start_logout)
        self.copy_code_button.clicked.connect(self._copy_code)
        self.close_button.clicked.connect(self.reject)
        self.continue_button.clicked.connect(self.accept)

        self._stateDetected.connect(self._on_state)
        self._installStage.connect(self._on_install_stage)
        self._installProgress.connect(self._on_install_progress)
        self._installFinished.connect(self._on_install_finished)
        self._loginOutput.connect(self._on_login_output)
        self._loginCode.connect(self._on_login_code)
        self._loginFinished.connect(self._on_login_finished)
        self._logoutFinished.connect(self._on_logout_finished)

    def _update_ui(self) -> None:
        s = self.state
        has_cli = bool(s.cli_path)
        busy = self._checking or self._installing or self._login_active or self._logging_out

        # 1 · Kiro CLI
        if self._installing:
            self.cli_state.setText("… Instalace Kiro CLI probíhá")
        elif self._checking and not has_cli:
            self.cli_state.setText("Kontroluji Kiro CLI…")
        elif has_cli:
            version = f" {s.cli_version}" if s.cli_version else ""
            self.cli_state.setText(f"✓ Kiro CLI{version} je nainstalované")
        else:
            self.cli_state.setText("✗ Kiro CLI není nainstalované")

        self.install_button.setVisible(not has_cli and not self._installing)
        self.install_button.setEnabled(not busy)
        self.install_cancel_button.setVisible(self._installing and self._download_phase)
        self.install_progress.setVisible(self._installing and self._download_phase)
        if self._cli_message:
            self.cli_note.setText(self._cli_message)
        else:
            self.cli_note.setText("" if has_cli else _INSTALL_HINT)
        self.cli_note.setVisible(bool(self.cli_note.text()))

        # 2 · Přihlášení
        offer_login = has_cli and not s.logged_in and not self._login_active
        if not has_cli:
            self.login_state.setText("Nejdřív nainstaluj Kiro CLI.")
        elif self._login_active:
            self.login_state.setText("… Přihlašování probíhá")
        elif self._checking:
            self.login_state.setText("Kontroluji přihlášení…")
        elif s.logged_in:
            detail = f" – {s.login_detail}" if s.login_detail else ""
            self.login_state.setText(f"✓ Přihlášeno{detail}")
        else:
            self.login_state.setText("✗ Nepřihlášeno")

        self.login_button.setVisible(offer_login)
        self.login_button.setEnabled(not busy)
        self.code_row.setVisible(offer_login)
        self.code_login_button.setEnabled(not busy)
        self.login_cancel_button.setVisible(self._login_active)
        self.logout_button.setVisible(has_cli and s.logged_in and not self._login_active)
        self.logout_button.setEnabled(not busy)
        self.device_box.setVisible(self._login_active and bool(self.device_code.text()))

        if self._login_message:
            self.login_note.setText(self._login_message)
        else:
            self.login_note.setText(_ACCOUNT_HINT if offer_login else "")
        self.login_note.setVisible(bool(self.login_note.text()))

        self.continue_button.setEnabled(s.ready and not busy)
        self.continue_button.setDefault(s.ready and not busy)
        self.adjustSize()

    # ── stav ──────────────────────────────────────────────────

    def _refresh(self) -> None:
        if self._checking:
            return
        self._checking = True
        self._update_ui()

        def worker() -> None:
            self._stateDetected.emit(detect_state())

        threading.Thread(target=worker, daemon=True).start()

    def _on_state(self, state: SetupState) -> None:
        self._checking = False
        self.state = state
        if state.ready:
            self._login_message = None
        self._update_ui()
        if state.ready and self._auto_close and self.isVisible():
            self.login_note.setText("✓ Hotovo, připojuji agenta…")
            self.login_note.setVisible(True)
            QTimer.singleShot(900, self._auto_accept)

    def _auto_accept(self) -> None:
        if self.isVisible() and self.state.ready:
            self.accept()

    # ── instalace ─────────────────────────────────────────────

    def _start_install(self) -> None:
        if self._installing:
            return
        self._installing = True
        self._download_phase = True
        self._install_cancel.clear()
        self._cli_message = "Připravuji instalaci…"
        self.install_progress.setValue(0)
        self.install_progress.setFormat("")
        self._update_ui()

        cancel = self._install_cancel
        last_percent = [-1]

        def on_progress(received: int, total: int) -> None:
            percent = int(received * 100 / total) if total else 0
            if percent == last_percent[0]:
                return  # neposílat do GUI každý megabajt
            last_percent[0] = percent
            size = f"{received / _MB:.0f} / {total / _MB:.0f} MB" if total else f"{received / _MB:.0f} MB"
            self._installProgress.emit(percent, size)

        def worker() -> None:
            try:
                cli_path = install_kiro_cli(self._installStage.emit, on_progress, cancel)
            except SetupError as exc:
                self._installFinished.emit(False, str(exc))
                return
            except Exception as exc:  # noqa: BLE001 - uživatel musí vidět, co se stalo
                self._installFinished.emit(False, f"Neočekávaná chyba: {exc}")
                return
            self._installFinished.emit(True, cli_path)

        threading.Thread(target=worker, daemon=True).start()

    def _cancel_install(self) -> None:
        if self._installing and self._download_phase:
            self._install_cancel.set()
            self._cli_message = "Ruším stahování…"
            self._update_ui()

    def _on_install_stage(self, text: str) -> None:
        if text.startswith("Instaluji"):
            self._download_phase = False  # msiexec už zrušit nejde
        self._cli_message = text
        self._update_ui()

    def _on_install_progress(self, percent: int, size: str) -> None:
        self.install_progress.setValue(percent)
        self.install_progress.setFormat(f"{percent} %  ·  {size}")

    def _on_install_finished(self, ok: bool, detail: str) -> None:
        self._installing = False
        self._download_phase = False
        if ok:
            self.changed = True
            self._cli_message = "✓ Kiro CLI je nainstalované. Teď se přihlas."
            self._refresh()
        else:
            self._cli_message = f"✗ {detail}\n\nRučně v PowerShellu:  {MANUAL_INSTALL_COMMAND}"
            self._update_ui()

    # ── přihlášení ────────────────────────────────────────────

    def _start_login(self, args: list[str]) -> None:
        cli_path = self.state.cli_path
        if self._login_active or not cli_path:
            return
        self.device_code.setText("")
        self._login_message = (
            "Za chvíli se zobrazí kód, prohlížeč se otevře sám."
            if args
            else "Otevírám prohlížeč… Dokonči přihlášení tam, aplikace počká."
        )
        session = LoginSession(
            cli_path,
            args,
            on_output=self._loginOutput.emit,
            on_code=self._loginCode.emit,
            on_finished=self._loginFinished.emit,
        )
        try:
            session.start()
        except SetupError as exc:
            self._login_message = f"✗ {exc}"
            self._update_ui()
            return
        self._login = session
        self._login_active = True
        self._update_ui()

    def _start_code_login(self) -> None:
        key = self.code_method.currentData()
        if key in LOGIN_CODE_METHODS:
            self._start_login(LOGIN_CODE_METHODS[key][1])

    def _cancel_login(self) -> None:
        if self._login is not None:
            self._login.cancel()

    def _on_login_output(self, line: str) -> None:
        if not self._login_active or line.startswith("Code:"):
            return
        self._login_message = f"Dokonči přihlášení v prohlížeči, aplikace počká.\nkiro-cli: {line}"
        self._update_ui()

    def _on_login_code(self, code: str) -> None:
        self.device_code.setText(code)
        self._update_ui()

    def _on_login_finished(self, ok: bool, detail: str) -> None:
        self._login_active = False
        self._login = None
        self.device_code.setText("")
        if ok:
            self.changed = True
            self._login_message = "✓ Přihlášení proběhlo, ověřuji účet…"
            self._refresh()
        else:
            self._login_message = f"✗ {detail}"
            self._update_ui()

    def _copy_code(self) -> None:
        clipboard = QGuiApplication.clipboard()
        if clipboard is not None and self.device_code.text():
            clipboard.setText(self.device_code.text())

    # ── odhlášení ─────────────────────────────────────────────

    def _start_logout(self) -> None:
        cli_path = self.state.cli_path
        if not cli_path or self._logging_out:
            return
        self._logging_out = True
        self._login_message = "Odhlašuji…"
        self._update_ui()

        def worker() -> None:
            ok, detail = logout(cli_path)
            self._logoutFinished.emit(ok, detail)

        threading.Thread(target=worker, daemon=True).start()

    def _on_logout_finished(self, ok: bool, detail: str) -> None:
        self._logging_out = False
        self.changed = True
        self._login_message = "Odhlášeno." if ok else f"✗ Odhlášení selhalo: {detail}"
        self._refresh()

    # ── zavření ───────────────────────────────────────────────

    def reject(self) -> None:  # noqa: D401 - Qt API (ZAVŘÍT, Esc, křížek)
        if self._installing:
            if not self._download_phase:
                QMessageBox.information(
                    self,
                    self.windowTitle(),
                    "Instalace Kiro CLI právě běží. Okno půjde zavřít, až doběhne.",
                )
                return
            # vlastní tlačítka - standardní Yes/No by bez překladů Qt zůstala anglicky
            box = QMessageBox(self)
            box.setWindowTitle(self.windowTitle())
            box.setIcon(QMessageBox.Icon.Question)
            box.setText("Kiro CLI se ještě stahuje. Opravdu stahování zrušit?")
            stop_button = box.addButton("ZRUŠIT STAHOVÁNÍ", QMessageBox.ButtonRole.AcceptRole)
            keep_button = box.addButton("STAHOVAT DÁL", QMessageBox.ButtonRole.RejectRole)
            box.setDefaultButton(keep_button)
            box.exec()
            if box.clickedButton() is not stop_button:
                return
            self._install_cancel.set()
        super().reject()

    def done(self, result: int) -> None:
        # rozběhnuté přihlašování by jinak v pozadí čekalo na prohlížeč
        if self._login is not None:
            self._login.cancel()
        super().done(result)
