from PyQt6.QtCore import QThread, pyqtSignal, QMutex, QWaitCondition
from typing import Callable, Optional
import inspect

class BaseWorker(QThread):
    finished = pyqtSignal()
    error = pyqtSignal(str)
    progress = pyqtSignal(str)
    pause_requested = pyqtSignal(str)

    def __init__(self, target: Callable, args: tuple = (), kwargs: Optional[dict] = None):
        super().__init__()
        self.target = target
        self.args = args
        self.kwargs = kwargs or {}
        self._paused = False
        self._stopped = False
        self._mutex = QMutex()
        self._cond = QWaitCondition()

    def run(self):
        try:
            sig = inspect.signature(self.target)
            if 'progress_callback' in sig.parameters:
                self.kwargs['progress_callback'] = self.progress.emit
            if 'pause_check_callback' in sig.parameters:
                self.kwargs['pause_check_callback'] = self._is_paused
            if 'stop_check_callback' in sig.parameters:
                self.kwargs['stop_check_callback'] = self._is_stopped

            self.target(*self.args, **self.kwargs)
            self.finished.emit()
        except Exception as e:
            self.error.emit(str(e))

    def pause(self):
        self._mutex.lock()
        self._paused = True
        self._mutex.unlock()
        self.pause_requested.emit("Пауза")

    def resume(self):
        self._mutex.lock()
        self._paused = False
        self._cond.wakeAll()
        self._mutex.unlock()

    def stop(self):
        self._mutex.lock()
        self._stopped = True
        self._paused = False
        self._cond.wakeAll()
        self._mutex.unlock()

    def _is_paused(self) -> bool:
        self._mutex.lock()
        p = self._paused
        self._mutex.unlock()
        return p

    def _is_stopped(self) -> bool:
        self._mutex.lock()
        s = self._stopped
        self._mutex.unlock()
        return s