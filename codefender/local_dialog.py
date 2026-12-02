"""
Dialog MODELY - příprava lokálního (offline) režimu.

Stáhne runtime llama.cpp a vybraný model (obojí ověřené SHA-256 podle
manifestu), umí importovat vlastní .gguf a vybrat zařízení (grafika/CPU).
Stahuje se jednou, potom lokální režim funguje bez internetu.

Blokující práce běží v pracovních vláknech, do GUI se vrací přes signály.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .local.runtime import (
    GpuDevice,
    LocalSetupError,
    Manifest,
    ModelInfo,
    delete_model,
    import_gguf,
    install_model,
    install_runtime,
    installed_models,
    installed_runtime,
    list_gpu_devices,
    load_manifest,
    models_dir,
    partial_download_size,
    recommend_model,
)
from .paths import browse_start_dir

_MB = 1024 * 1024
_GB = 1024 * _MB

DEVICE_CHOICES = (
    ("auto", "Automaticky – grafika (Vulkan), při chybě procesor"),
    ("cpu", "Jen procesor (CPU)"),
)

_INTRO = (
    "Lokální režim analyzuje kód přímo na tomhle počítači, bez internetu a bez účtu. "
    "Je méně spolehlivý než Kiro – nálezy ber jako orientační. Runtime a model se stahují "
    "jen jednou a před použitím se ověří jejich kontrolní součet SHA-256."
)


def _size(num: int) -> str:
    return f"{num / _GB:.1f} GB" if num >= _GB else f"{num / _MB:.0f} MB"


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


@dataclass
class LocalState:
    manifest: Manifest | None = None
    runtime_variant: str = ""
    installed: list[ModelInfo] = field(default_factory=list)
    devices: list[GpuDevice] = field(default_factory=list)
    recommended: str = ""
    error: str = ""


def detect_local_state() -> LocalState:
    """Blokuje (llama-server --list-devices) - volat mimo GUI vlákno."""
    state = LocalState()
    try:
        state.manifest = load_manifest()
    except LocalSetupError as exc:
        state.error = str(exc)
        return state
    runtime = installed_runtime(state.manifest)
    if runtime is not None:
        state.runtime_variant = runtime[0]
        state.devices = list_gpu_devices(runtime[1])
    state.installed = installed_models(state.manifest)
    recommended = recommend_model(state.manifest, state.devices)
    state.recommended = recommended.id if recommended else ""
    return state


class LocalModelsDialog(QDialog):
    """Okno MODELY. Po POUŽÍT drží výběr v `selected_model` a `selected_device`."""

    _stateDetected = Signal(object)
    _progress = Signal(int, str)
    _jobFinished = Signal(str, bool, str)  # druh úlohy, úspěch, zpráva

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("CODEfender – lokální model")
        self.setModal(True)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setMinimumWidth(640)

        self.state = LocalState()
        self.selected_model = ""
        self.selected_device = "auto"
        self.active_model = ""  # model, který právě běží v serveru (nejde smazat)
        self.changed = False

        self._checking = False
        self._job = ""  # "" | runtime | model | import | delete
        self._cancel = threading.Event()
        self._runtime_message: str | None = None
        self._model_message: str | None = None

        self._build_ui()
        self._wire()

    # ── veřejné API ───────────────────────────────────────────

    def open_dialog(self, model_id: str, device: str, active_model: str = "") -> None:
        self.selected_model = model_id
        self.selected_device = device if device in dict(DEVICE_CHOICES) else "auto"
        self.active_model = active_model
        self.changed = False
        self._runtime_message = None
        self._model_message = None
        index = self.device_combo.findData(self.selected_device)
        self.device_combo.setCurrentIndex(max(index, 0))
        self._refresh()
        self.open()

    def is_ready(self) -> bool:
        return bool(self.state.runtime_variant) and any(m.id == self.selected_model for m in self.state.installed)

    def shutdown(self) -> None:
        self._cancel.set()

    # ── UI ────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 16, 22, 16)
        layout.setSpacing(8)

        title = QLabel("Lokální model")
        title.setObjectName("TitleLabel")
        layout.addWidget(title)
        layout.addWidget(_hint_label(_INTRO))

        runtime_title = QLabel("1 · RUNTIME (llama.cpp)")
        runtime_title.setObjectName("SectionLabel")
        layout.addWidget(runtime_title)
        self.runtime_state = _state_label()
        layout.addWidget(self.runtime_state)
        runtime_row = QHBoxLayout()
        self.runtime_button = QPushButton("STÁHNOUT RUNTIME")
        runtime_row.addWidget(self.runtime_button)
        runtime_row.addStretch(1)
        layout.addLayout(runtime_row)
        self.runtime_note = _hint_label()
        layout.addWidget(self.runtime_note)

        model_title = QLabel("2 · MODEL")
        model_title.setObjectName("SectionLabel")
        layout.addWidget(model_title)
        self.model_combo = QComboBox()
        self.model_combo.setMinimumWidth(420)
        layout.addWidget(self.model_combo)
        self.model_state = _state_label()
        layout.addWidget(self.model_state)
        model_row = QHBoxLayout()
        self.download_button = QPushButton("STÁHNOUT MODEL")
        self.delete_button = QPushButton("SMAZAT")
        self.delete_button.setObjectName("SecondaryButton")
        self.import_button = QPushButton("IMPORTOVAT .GGUF")
        self.import_button.setObjectName("SecondaryButton")
        self.import_button.setToolTip("Přidat vlastní model ve formátu GGUF (např. stažený na jiném počítači)")
        model_row.addWidget(self.download_button)
        model_row.addWidget(self.delete_button)
        model_row.addWidget(self.import_button)
        model_row.addStretch(1)
        layout.addLayout(model_row)

        progress_row = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.cancel_button = QPushButton("ZRUŠIT")
        self.cancel_button.setObjectName("SecondaryButton")
        progress_row.addWidget(self.progress, stretch=1)
        progress_row.addWidget(self.cancel_button)
        self.progress_box = QWidget()
        self.progress_box.setLayout(progress_row)
        progress_row.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.progress_box)
        self.model_note = _hint_label()
        layout.addWidget(self.model_note)

        device_title = QLabel("3 · ZAŘÍZENÍ")
        device_title.setObjectName("SectionLabel")
        layout.addWidget(device_title)
        self.device_combo = QComboBox()
        for key, label in DEVICE_CHOICES:
            self.device_combo.addItem(label, key)
        layout.addWidget(self.device_combo)
        self.device_note = _hint_label()
        layout.addWidget(self.device_note)

        layout.addSpacing(6)
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        self.close_button = QPushButton("ZAVŘÍT")
        self.close_button.setObjectName("SecondaryButton")
        self.use_button = QPushButton("POUŽÍT")
        bottom.addWidget(self.close_button)
        bottom.addWidget(self.use_button)
        layout.addLayout(bottom)

    def _wire(self) -> None:
        self.runtime_button.clicked.connect(self._start_runtime_download)
        self.download_button.clicked.connect(self._start_model_download)
        self.delete_button.clicked.connect(self._delete_model)
        self.import_button.clicked.connect(self._import_model)
        self.cancel_button.clicked.connect(self._cancel_job)
        self.model_combo.currentIndexChanged.connect(self._on_model_selected)
        self.device_combo.currentIndexChanged.connect(self._on_device_selected)
        self.close_button.clicked.connect(self.reject)
        self.use_button.clicked.connect(self._accept_choice)

        self._stateDetected.connect(self._on_state)
        self._progress.connect(self._on_progress)
        self._jobFinished.connect(self._on_job_finished)

    # ── stav ──────────────────────────────────────────────────

    def _refresh(self) -> None:
        if self._checking:
            return
        self._checking = True
        self._update_ui()

        def worker() -> None:
            self._stateDetected.emit(detect_local_state())

        threading.Thread(target=worker, daemon=True).start()

    def _on_state(self, state: LocalState) -> None:
        self._checking = False
        self.state = state
        if not self.selected_model or not any(
            m.id == self.selected_model for m in self._all_models()
        ):
            installed = [m.id for m in state.installed]
            self.selected_model = (
                installed[0] if installed else (state.recommended or (state.manifest.default_model if state.manifest else ""))
            )
        self._fill_models()
        self._update_ui()

    def _all_models(self) -> list[ModelInfo]:
        models = list(self.state.manifest.models) if self.state.manifest else []
        known = {m.id for m in models}
        models += [m for m in self.state.installed if m.id not in known]
        return models

    def _fill_models(self) -> None:
        installed = {m.id for m in self.state.installed}
        self.model_combo.blockSignals(True)
        self.model_combo.clear()
        for model in self._all_models():
            marks = []
            if model.id in installed:
                marks.append("✓ staženo")
            if model.id == self.state.recommended:
                marks.append("doporučeno pro tento počítač")
            size = f" · {_size(model.size)}" if model.size else ""
            suffix = f"   [{', '.join(marks)}]" if marks else ""
            self.model_combo.addItem(f"{model.label}{size}{suffix}", model.id)
        index = self.model_combo.findData(self.selected_model)
        self.model_combo.setCurrentIndex(max(index, 0))
        if self.model_combo.count():
            self.selected_model = self.model_combo.currentData()
        self.model_combo.blockSignals(False)

    def _current_model(self) -> ModelInfo | None:
        return next((m for m in self._all_models() if m.id == self.selected_model), None)

    def _update_ui(self) -> None:
        busy = self._checking or bool(self._job)
        manifest = self.state.manifest

        # 1 · runtime
        if self.state.error:
            self.runtime_state.setText(f"✗ {self.state.error}")
        elif self._checking and not self.state.runtime_variant:
            self.runtime_state.setText("Kontroluji…")
        elif self.state.runtime_variant and manifest:
            variant = manifest.variants[self.state.runtime_variant]
            self.runtime_state.setText(
                f"✓ {manifest.runtime_name} {manifest.runtime_release} (build {manifest.runtime_build}) – {variant.label}"
            )
        else:
            self.runtime_state.setText("✗ Runtime llama.cpp ještě není stažený")
        has_runtime = bool(self.state.runtime_variant)
        runtime_size = manifest.variants["vulkan"].size if manifest and "vulkan" in manifest.variants else 0
        self.runtime_button.setText(f"STÁHNOUT RUNTIME ({_size(runtime_size)})" if runtime_size else "STÁHNOUT RUNTIME")
        self.runtime_button.setVisible(not has_runtime and self._job != "runtime")
        self.runtime_button.setEnabled(not busy and manifest is not None)
        self.runtime_note.setText(self._runtime_message or "")
        self.runtime_note.setVisible(bool(self.runtime_note.text()))

        # 2 · model
        model = self._current_model()
        installed = {m.id for m in self.state.installed}
        if model is None:
            self.model_state.setText("Vyber model.")
        else:
            details = []
            if model.size:
                details.append(_size(model.size))
            if model.license:
                details.append(f"licence {model.license}")
            if model.source:
                details.append(model.source)
            status = "✓ staženo" if model.id in installed else "✗ není staženo"
            partial = partial_download_size(model) if model.id not in installed and not model.custom else 0
            if partial:
                status += f" (rozpracováno {_size(partial)}, naváže se)"
            self.model_state.setText(f"{status} · {' · '.join(details)}\n{model.hint}".strip())

        can_download = model is not None and not model.custom and model.id not in installed
        self.download_button.setVisible(can_download and self._job != "model")
        self.download_button.setEnabled(not busy)
        if can_download and model is not None:
            self.download_button.setText(f"STÁHNOUT MODEL ({_size(model.size)})")
        self.delete_button.setVisible(model is not None and model.id in installed)
        self.delete_button.setEnabled(not busy and model is not None and model.id != self.active_model)
        self.delete_button.setToolTip(
            "Model právě běží – nejdřív přepni na jiný" if model is not None and model.id == self.active_model else ""
        )
        self.import_button.setEnabled(not busy)
        self.progress_box.setVisible(self._job in ("runtime", "model", "import"))
        self.cancel_button.setEnabled(self._job in ("runtime", "model", "import"))
        self.model_note.setText(self._model_message or "")
        self.model_note.setVisible(bool(self.model_note.text()))

        # 3 · zařízení
        if self.state.devices:
            best = max(self.state.devices, key=lambda d: d.free_mib)
            self.device_note.setText(
                f"Nalezená grafika: {best.name} · {best.free_mib / 1024:.1f} GB volné paměti z {best.total_mib / 1024:.1f} GB"
            )
        elif has_runtime:
            self.device_note.setText("Grafika s podporou Vulkan nenalezena – model poběží na procesoru (pomaleji).")
        else:
            self.device_note.setText("Grafika se zjistí po stažení runtime.")

        ready = has_runtime and model is not None and model.id in installed
        self.use_button.setEnabled(ready and not busy)
        self.use_button.setDefault(ready and not busy)
        self.adjustSize()

    def _on_model_selected(self, index: int) -> None:
        if index >= 0:
            self.selected_model = self.model_combo.itemData(index)
            self._model_message = None
            self._update_ui()

    def _on_device_selected(self, index: int) -> None:
        if index >= 0:
            self.selected_device = self.device_combo.itemData(index)

    # ── úlohy na pozadí ───────────────────────────────────────

    def _run_job(self, kind: str, target) -> None:  # noqa: ANN001 - callable bez argumentů
        self._job = kind
        self._cancel.clear()
        self.progress.setValue(0)
        self.progress.setFormat("")
        self._update_ui()

        def worker() -> None:
            try:
                message = target()
            except LocalSetupError as exc:
                self._jobFinished.emit(kind, False, str(exc))
                return
            except Exception as exc:  # noqa: BLE001 - uživatel musí vidět, co se stalo
                self._jobFinished.emit(kind, False, f"Neočekávaná chyba: {exc}")
                return
            self._jobFinished.emit(kind, True, message or "")

        threading.Thread(target=worker, daemon=True).start()

    def _progress_fn(self):  # noqa: ANN202
        last = [-1]

        def on_progress(received: int, total: int) -> None:
            percent = int(received * 100 / total) if total else 0
            if percent == last[0]:
                return
            last[0] = percent
            text = f"{_size(received)} / {_size(total)}" if total else _size(received)
            self._progress.emit(percent, text)

        return on_progress

    def _on_progress(self, percent: int, text: str) -> None:
        self.progress.setValue(percent)
        self.progress.setFormat(f"{percent} %  ·  {text}")

    def _start_runtime_download(self) -> None:
        manifest = self.state.manifest
        if manifest is None or self._job:
            return
        self._runtime_message = "Stahuji runtime llama.cpp…"
        progress = self._progress_fn()

        def job() -> str:
            install_runtime(manifest, "vulkan", progress, self._cancel)
            return "✓ Runtime je připravený."

        self._run_job("runtime", job)

    def _start_model_download(self) -> None:
        model = self._current_model()
        if model is None or self._job:
            return
        self._model_message = f"Stahuji {model.label}… Okno můžeš nechat otevřené, stahování jde přerušit a později navázat."
        progress = self._progress_fn()

        def job() -> str:
            install_model(model, progress, self._cancel)
            return f"✓ {model.label} je stažený a ověřený."

        self._run_job("model", job)

    def _import_model(self) -> None:
        if self._job:
            return
        path_str, _ = QFileDialog.getOpenFileName(
            self, "Vyber model ve formátu GGUF", str(browse_start_dir()), "Model GGUF (*.gguf)"
        )
        if not path_str:
            return
        source = Path(path_str)
        self._model_message = f"Kopíruji {source.name} do {models_dir()}…"
        progress = self._progress_fn()

        def job() -> str:
            info = import_gguf(source, progress, self._cancel)
            self.selected_model = info.id
            return f"✓ Model {info.name} je importovaný."

        self._run_job("import", job)

    def _delete_model(self) -> None:
        model = self._current_model()
        if model is None or self._job or model.id == self.active_model:
            return
        box = QMessageBox(self)
        box.setWindowTitle(self.windowTitle())
        box.setIcon(QMessageBox.Icon.Question)
        box.setText(f"Smazat model {model.label} ({_size(model.size)}) z disku?")
        delete = box.addButton("SMAZAT", QMessageBox.ButtonRole.AcceptRole)
        keep = box.addButton("NECHAT", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(keep)
        box.exec()
        if box.clickedButton() is not delete:
            return

        def job() -> str:
            delete_model(model)
            return f"Model {model.label} je smazaný."

        self._run_job("delete", job)

    def _cancel_job(self) -> None:
        if self._job in ("runtime", "model", "import"):
            self._cancel.set()

    def _on_job_finished(self, kind: str, ok: bool, message: str) -> None:
        self._job = ""
        if ok:
            self.changed = True
        if kind == "runtime":
            self._runtime_message = message if ok else f"✗ {message}"
        else:
            self._model_message = message if ok else f"✗ {message}"
        self._refresh()

    # ── zavření ───────────────────────────────────────────────

    def _accept_choice(self) -> None:
        if self.is_ready():
            self.accept()

    def reject(self) -> None:  # noqa: D401 - Qt API
        if self._job in ("runtime", "model", "import"):
            box = QMessageBox(self)
            box.setWindowTitle(self.windowTitle())
            box.setIcon(QMessageBox.Icon.Question)
            box.setText("Stahování ještě běží. Přerušit ho? (Příště naváže.)")
            stop = box.addButton("PŘERUŠIT", QMessageBox.ButtonRole.AcceptRole)
            keep = box.addButton("POKRAČOVAT", QMessageBox.ButtonRole.RejectRole)
            box.setDefaultButton(keep)
            box.exec()
            if box.clickedButton() is not stop:
                return
            self._cancel.set()
        super().reject()
