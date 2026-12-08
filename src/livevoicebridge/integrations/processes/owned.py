import time
from collections.abc import Callable
from threading import Event, Lock, Thread

from livevoicebridge import _native


class OwnedProcess:
    """Readiness belongs to protocol probes; process ownership belongs to Rust."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._process = _native.ManagedProcess()
        self._executable = ""
        self._stop_event = Event()
        self._async_cancel: Event | None = None
        self._generation = 0
        self._thread: Thread | None = None

    def ensure(self, executable: str, probe: Callable[[], bool]) -> None:
        with self._lock:
            self._stop_event.clear()
            cancel = Event()
        self._ensure(executable, probe, cancel)

    def _ensure(self, executable: str, probe: Callable[[], bool], cancel: Event) -> None:
        if probe():
            return
        if not executable:
            raise RuntimeError("接続できません。外部エンジンを起動するか、実行ファイルを指定してください。")
        with self._lock:
            if cancel.is_set() or self._stop_event.is_set():
                return
            if self._process.is_running() and self._executable != executable:
                self._process.close()
                self._executable = ""
            if not self._process.is_running():
                self._executable = executable
                self._process.start(executable)
            generation = self._generation
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if cancel.is_set() or self._stop_event.is_set():
                return
            with self._lock:
                if generation != self._generation or not self._process.is_running():
                    break
            if probe():
                return
            if cancel.wait(0.1) or self._stop_event.is_set():
                return
        if cancel.is_set() or self._stop_event.is_set():
            return
        with self._lock:
            if generation == self._generation:
                self._process.close()
                self._executable = ""
        raise TimeoutError("音声エンジンの起動を確認できませんでした。")

    def start_async(
        self,
        executable: str,
        probe: Callable[[], bool],
        notify: Callable[[str], None],
        label: str,
    ) -> None:
        with self._lock:
            self._stop_event.clear()
            previous_cancel = self._async_cancel
            previous_thread = self._thread
            if previous_cancel is not None:
                previous_cancel.set()
            cancel = Event()
            self._async_cancel = cancel
            self._generation += 1

            def run() -> None:
                if previous_thread is not None and previous_thread.is_alive():
                    previous_thread.join(timeout=3)
                if cancel.is_set() or self._stop_event.is_set():
                    return
                try:
                    if probe():
                        return
                    if not executable:
                        notify(f"[{label}] 実行ファイルが未設定のため自動起動をスキップしました。")
                        return
                    notify(f"[{label}] 音声エンジンを起動しています...")
                    self._ensure(executable, probe, cancel)
                    if not cancel.is_set() and not self._stop_event.is_set():
                        notify(f"[{label}] 音声エンジンを起動しました。")
                except Exception as exc:
                    if not cancel.is_set() and not self._stop_event.is_set():
                        notify(f"[{label}] 自動起動に失敗しました: {exc}")

            thread = Thread(target=run, name=f"tts-autostart-{label}", daemon=True)
            self._thread = thread
            thread.start()

    def close(self) -> None:
        with self._lock:
            self._stop_event.set()
            if self._async_cancel is not None:
                self._async_cancel.set()
                self._async_cancel = None
            self._generation += 1
            thread = self._thread
            self._thread = None
        if thread is not None and thread.is_alive():
            thread.join(timeout=3)
        with self._lock:
            self._process.close()
            self._executable = ""
