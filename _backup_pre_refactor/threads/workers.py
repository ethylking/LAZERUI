from threads.baseworker import BaseWorker
from utils.math.data_processor import DataProcessor
from PyQt6.QtCore import QThread, pyqtSignal, QMutex, QWaitCondition

class ExperimentWorker(BaseWorker):
    def __init__(self, spectramaker, method_name: str, params: dict):
        target = getattr(spectramaker, method_name)
        super().__init__(target, kwargs=params)

class FileProcessingWorker(BaseWorker):
    def __init__(self, folder_path, left_bound, right_bound, baseline_type):
        target = DataProcessor.process_spectrum_files
        super().__init__(target, args=(folder_path, left_bound, right_bound, baseline_type))
        self.finished_signal = self.finished

class SimpleWorker(QThread):
    finished = pyqtSignal(object)
    error = pyqtSignal(str)
    progress = pyqtSignal(str)

    def __init__(self, target, *args, **kwargs):
        super().__init__()
        self.target = target
        self.args = args
        self.kwargs = kwargs

    def run(self):
        try:
            result = self.target(*self.args, **self.kwargs)
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))