"""
llama.cpp server jako podproces aplikace.

* poslouchá jen na 127.0.0.1 a náhodném volném portu,
* každé spuštění má nový náhodný API klíč (jiné programy na počítači se
  k modelu bez něj nedostanou),
* na Windows je proces v Job Objectu s KILL_ON_JOB_CLOSE - systém ho ukončí
  i ve chvíli, kdy aplikace spadne nebo ji někdo zabije ve Správci úloh,
* výstup serveru jde do llama-server.log.

Komunikace přes OpenAI-kompatibilní /v1/chat/completions. Strukturovaný
výstup vynucuje JSON schéma (llama.cpp ho převede na gramatiku), takže
odpověď modelu jde vždy naparsovat.
"""

from __future__ import annotations

import http.client
import json
import os
import secrets
import socket
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any, Callable

_HOST = "127.0.0.1"
_HEALTH_POLL_S = 0.5
_LOG_TAIL_LINES = 25


class LocalModelError(RuntimeError):
    """Chyba lokálního modelu nebo serveru. Zpráva je pro uživatele."""


class GenerationCancelled(LocalModelError):
    """Generování přerušil uživatel."""


def _no_window() -> int:
    if sys.platform == "win32":
        return getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return 0


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((_HOST, 0))
        return int(sock.getsockname()[1])


# ─────────────────────────────────────────────────────────────
# Windows Job Object - server zemře spolu s aplikací
# ─────────────────────────────────────────────────────────────


class _KillOnCloseJob:
    """Job Object, který při zavření handle (i pádem aplikace) ukončí přiřazené procesy."""

    def __init__(self) -> None:
        self.handle = None
        if sys.platform != "win32":
            return
        import ctypes
        from ctypes import wintypes

        class IO_COUNTERS(ctypes.Structure):  # noqa: N801 - název z WinAPI
            _fields_ = [
                (name, ctypes.c_ulonglong)
                for name in (
                    "ReadOperationCount",
                    "WriteOperationCount",
                    "OtherOperationCount",
                    "ReadTransferCount",
                    "WriteTransferCount",
                    "OtherTransferCount",
                )
            ]

        class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):  # noqa: N801
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_int64),
                ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wintypes.DWORD),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD),
            ]

        class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):  # noqa: N801
            _fields_ = [
                ("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
                ("IoInfo", IO_COUNTERS),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        self._ctypes = ctypes
        self._kernel32 = kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateJobObjectW.restype = wintypes.HANDLE
        kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        kernel32.SetInformationJobObject.restype = wintypes.BOOL
        kernel32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel32.AssignProcessToJobObject.restype = wintypes.BOOL
        kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

        handle = kernel32.CreateJobObjectW(None, None)
        if not handle:
            return
        info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        ok = kernel32.SetInformationJobObject(handle, 9, ctypes.byref(info), ctypes.sizeof(info))
        if not ok:
            kernel32.CloseHandle(handle)
            return
        self.handle = handle

    def assign(self, pid: int) -> bool:
        if not self.handle:
            return False
        process = self._kernel32.OpenProcess(0x0100 | 0x0001, False, pid)  # SET_QUOTA | TERMINATE
        if not process:
            return False
        try:
            return bool(self._kernel32.AssignProcessToJobObject(self.handle, process))
        finally:
            self._kernel32.CloseHandle(process)

    def close(self) -> None:
        if self.handle:
            self._kernel32.CloseHandle(self.handle)
            self.handle = None


# ─────────────────────────────────────────────────────────────
# Server
# ─────────────────────────────────────────────────────────────


class LlamaServer:
    """Jeden běžící `llama-server` s jedním modelem."""

    def __init__(
        self,
        server_exe: Path,
        model_path: Path,
        *,
        context: int,
        use_gpu: bool,
        log_path: Path,
        threads: int | None = None,
    ) -> None:
        self.server_exe = Path(server_exe)
        self.model_path = Path(model_path)
        self.context = context
        self.use_gpu = use_gpu
        self.log_path = Path(log_path)
        self.threads = threads or max(1, (os.cpu_count() or 4) // 2)

        self.port = 0
        self.api_key = ""
        self._proc: subprocess.Popen | None = None
        self._job: _KillOnCloseJob | None = None
        self._log_handle = None
        self._conn_lock = threading.Lock()
        self._stop_lock = threading.Lock()
        self._active: set[http.client.HTTPConnection] = set()

    # ── životní cyklus ────────────────────────────────────────

    def command(self) -> list[str]:
        cmd = [
            str(self.server_exe),
            "--model", str(self.model_path),
            "--host", _HOST,
            "--port", str(self.port),
            "--api-key", self.api_key,
            "--ctx-size", str(self.context),
            "--parallel", "1",
            "--threads", str(self.threads),
            "--jinja",
            "--no-webui",
            # přemýšlení (thinking) by jen zdržovalo - výstup stejně svazuje JSON schéma
            "--reasoning", "off",
        ]
        if not self.use_gpu:
            cmd += ["--device", "none", "--n-gpu-layers", "0"]
        # s GPU zůstává --n-gpu-layers na výchozím "auto": llama.cpp (--fit on)
        # sám rozloží vrstvy podle volné paměti grafiky, zbytek jde na CPU
        return cmd

    def props(self) -> dict[str, Any]:
        """/props - mimo jiné skutečná velikost kontextu (n_ctx), kterou server zvolil."""
        conn = http.client.HTTPConnection(_HOST, self.port, timeout=10)
        try:
            conn.request("GET", "/props", headers={"Authorization": f"Bearer {self.api_key}"})
            response = conn.getresponse()
            body = response.read()
            if response.status != 200:
                return {}
            return json.loads(body.decode("utf-8"))
        except (OSError, ValueError, http.client.HTTPException):
            return {}
        finally:
            conn.close()

    def context_size(self) -> int:
        settings = self.props().get("default_generation_settings") or {}
        try:
            return int(settings.get("n_ctx") or self.context)
        except (TypeError, ValueError):
            return self.context

    @property
    def running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def start(self, timeout: float = 300.0, cancel: threading.Event | None = None) -> None:
        """Spustí server a počká, až načte model (/health vrátí 200)."""
        if self.running:
            return
        if not self.server_exe.is_file():
            raise LocalModelError(f"Chybí {self.server_exe.name} – stáhni runtime v okně MODELY.")
        if not self.model_path.is_file():
            raise LocalModelError(f"Chybí soubor modelu {self.model_path.name} – stáhni ho v okně MODELY.")

        self.port = _free_port()
        self.api_key = secrets.token_urlsafe(24)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._log_handle = open(self.log_path, "w", encoding="utf-8", errors="replace")  # noqa: SIM115
        # klíč do logu nepatří - zapisuje se příkaz s maskou
        masked = [("***" if arg == self.api_key else arg) for arg in self.command()]
        self._log_handle.write("# " + " ".join(masked) + "\n")
        self._log_handle.flush()

        try:
            self._proc = subprocess.Popen(
                self.command(),
                stdin=subprocess.DEVNULL,
                stdout=self._log_handle,
                stderr=subprocess.STDOUT,
                cwd=str(self.server_exe.parent),
                creationflags=_no_window(),
            )
        except OSError as exc:
            self._close_log()
            raise LocalModelError(f"llama-server nejde spustit: {exc}") from exc

        self._job = _KillOnCloseJob()
        self._job.assign(self._proc.pid)

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if cancel is not None and cancel.is_set():
                self.stop()
                raise GenerationCancelled("Spouštění modelu přerušeno.")
            proc = self._proc
            if proc is None:
                raise GenerationCancelled("Spouštění modelu přerušeno.")
            if proc.poll() is not None:
                tail = self.log_tail()
                code = proc.returncode
                self.stop()
                raise LocalModelError(f"llama-server skončil při startu (kód {code}).\n\n{tail}")
            if self._health_ok():
                return
            time.sleep(_HEALTH_POLL_S)

        tail = self.log_tail()
        self.stop()
        raise LocalModelError(f"Model se nenačetl do {int(timeout)} s.\n\n{tail}")

    def _health_ok(self) -> bool:
        conn = http.client.HTTPConnection(_HOST, self.port, timeout=2)
        try:
            conn.request("GET", "/health")
            response = conn.getresponse()
            response.read()
            return response.status == 200
        except OSError:
            return False
        finally:
            conn.close()

    def stop(self) -> None:
        """Ukončí server. Bezpečné volat opakovaně i z více vláken."""
        self.cancel_requests()
        with self._stop_lock:
            proc, self._proc = self._proc, None
            job, self._job = self._job, None
            if proc is not None and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        pass
            if job is not None:
                job.close()
            self._close_log()

    def _close_log(self) -> None:
        if self._log_handle is not None:
            try:
                self._log_handle.close()
            except OSError:
                pass
            self._log_handle = None

    def log_tail(self, lines: int = _LOG_TAIL_LINES) -> str:
        try:
            with open(self.log_path, encoding="utf-8", errors="replace") as handle:
                return "".join(deque(handle, maxlen=lines)).strip()
        except OSError:
            return ""

    # ── požadavky ─────────────────────────────────────────────

    def cancel_requests(self) -> None:
        """Zavře rozběhnuté HTTP spojení - server po odpojení klienta generování ukončí."""
        with self._conn_lock:
            active = list(self._active)
        for conn in active:
            try:
                if conn.sock is not None:
                    conn.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                conn.close()
            except OSError:
                pass

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        schema: dict[str, Any] | None = None,
        max_tokens: int = 1024,
        temperature: float = 0.2,
        template_kwargs: dict[str, Any] | None = None,
        on_delta: Callable[[str], None] | None = None,
        cancel: threading.Event | None = None,
        timeout: float = 900.0,
    ) -> str:
        """Jedno volání chat completions. S on_delta streamuje text po kouscích."""
        if not self.running:
            raise LocalModelError("Lokální model neběží.")

        payload: dict[str, Any] = {
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "top_p": 0.9,
            "stream": on_delta is not None,
        }
        if schema is not None:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "codefender", "schema": schema, "strict": True},
            }
        if template_kwargs:
            payload["chat_template_kwargs"] = template_kwargs

        body = json.dumps(payload).encode("utf-8")
        conn = http.client.HTTPConnection(_HOST, self.port, timeout=timeout)
        with self._conn_lock:
            self._active.add(conn)
        try:
            if cancel is not None and cancel.is_set():
                raise GenerationCancelled("Přerušeno.")
            conn.request(
                "POST",
                "/v1/chat/completions",
                body=body,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self.api_key}",
                },
            )
            response = conn.getresponse()
            if response.status != 200:
                detail = response.read(4000).decode("utf-8", "replace")
                raise LocalModelError(self._describe_error(response.status, detail))

            if on_delta is None:
                data = json.loads(response.read().decode("utf-8"))
                choice = (data.get("choices") or [{}])[0]
                self.last_finish_reason = str(choice.get("finish_reason") or "")
                return str((choice.get("message") or {}).get("content") or "")

            self.last_finish_reason = ""
            parts: list[str] = []
            while True:
                raw = response.readline()
                if not raw:
                    break
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                data_text = line[5:].strip()
                if data_text == "[DONE]":
                    break
                try:
                    event = json.loads(data_text)
                except ValueError:
                    continue
                for choice in event.get("choices") or []:
                    delta = (choice.get("delta") or {}).get("content")
                    if delta:
                        parts.append(delta)
                        on_delta(delta)
                    if choice.get("finish_reason"):
                        self.last_finish_reason = str(choice["finish_reason"])
            return "".join(parts)
        except (OSError, http.client.HTTPException, ValueError) as exc:
            if (cancel is not None and cancel.is_set()) or not self.running:
                raise GenerationCancelled("Přerušeno.") from exc
            raise LocalModelError(f"Spojení s lokálním modelem selhalo: {exc}") from exc
        finally:
            with self._conn_lock:
                self._active.discard(conn)
            conn.close()

    # "stop" / "length" z poslední odpovědi - "length" znamená uříznutý výstup
    last_finish_reason = ""

    @staticmethod
    def _describe_error(status: int, detail: str) -> str:
        message = detail
        try:
            data = json.loads(detail)
            message = str((data.get("error") or {}).get("message") or detail)
        except ValueError:
            pass
        if "context" in message.lower() and ("exceed" in message.lower() or "size" in message.lower()):
            return "Vstup je pro kontext modelu příliš dlouhý. Rozděl soubor na menší části."
        return f"Lokální model vrátil chybu {status}: {message[:500]}"
